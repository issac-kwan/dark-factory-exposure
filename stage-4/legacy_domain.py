"""Exposure Stage 1 domain and validation; no network or persistence dependencies."""

import base64
import bisect
import copy
import hashlib
import json
import re
import sys
from collections import defaultdict
from functools import lru_cache

# Days have no upper bound in the protocol; retain exact JSON integers too.
sys.set_int_max_str_digits(0)


ID = re.compile(r"[A-Za-z0-9_.:-]{1,64}\Z", re.ASCII)
PACKAGE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}\Z", re.ASCII)
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})\Z", re.ASCII)


class Failure(Exception):
    def __init__(self, status, code, message=None):
        self.status = status
        self.body = {"error": {"code": code, "message": message or code.replace("_", " ")}}


def invalid():
    raise Failure(422, "validation_failed")


def require(condition):
    if not condition:
        invalid()


def fields(value, required, optional=()):
    require(type(value) is dict)
    require(set(required) <= value.keys() <= set(required) | set(optional))


def integer(value, minimum=0, maximum=None):
    require(type(value) is int and value >= minimum and (maximum is None or value <= maximum))


def pattern(value, regex):
    require(type(value) is str and regex.fullmatch(value) is not None)


def token(value):
    require(type(value) is str and bool(value))


def windows(value):
    require(type(value) is list and bool(value))
    for item in value:
        integer(item, 0, 6)
    require(len(set(value)) == len(value))


@lru_cache(maxsize=20000)
def version(value):
    return tuple(int(part) for part in value.split("."))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def parse_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                invalid()
            result[key] = value
        return result
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                          parse_constant=lambda _: invalid())
    except (ValueError, UnicodeError, RecursionError):
        invalid()


def validate_reset(body):
    fields(body, ("teams", "deployments", "feed_token", "scanner_token", "ops_token"))
    require(type(body["teams"]) is list and type(body["deployments"]) is list)
    ids, tokens = set(), set()
    for role in ("feed", "scanner", "ops"):
        value = body[role + "_token"]
        token(value)
        require(value not in tokens)
        tokens.add(value)
    for team in body["teams"]:
        fields(team, ("team_id", "token"))
        pattern(team["team_id"], ID)
        token(team["token"])
        require(team["team_id"] not in ids and team["token"] not in tokens)
        ids.add(team["team_id"])
        tokens.add(team["token"])
    deployment_ids = set()
    for deployment in body["deployments"]:
        fields(deployment, ("deployment_id", "team_id", "criticality", "windows"))
        pattern(deployment["deployment_id"], ID)
        pattern(deployment["team_id"], ID)
        require(deployment["deployment_id"] not in deployment_ids and deployment["team_id"] in ids)
        deployment_ids.add(deployment["deployment_id"])
        integer(deployment["criticality"], 1, 5)
        windows(deployment["windows"])


def validate_body(route, body):
    if route == "releases":
        fields(body, ("package", "version", "day"))
        pattern(body["package"], PACKAGE)
        pattern(body["version"], VERSION)
    elif route == "advisories":
        fields(body, ("advisory_id", "package", "ranges", "severity", "likelihood", "day"))
        pattern(body["advisory_id"], ID)
        pattern(body["package"], PACKAGE)
        integer(body["severity"], 0, 100)
        integer(body["likelihood"], 0, 1000)
        require(type(body["ranges"]) is list and 1 <= len(body["ranges"]) <= 10)
        for span in body["ranges"]:
            fields(span, ("introduced", "fixed"))
            for boundary in span.values():
                if boundary is not None:
                    pattern(boundary, VERSION)
            if span["introduced"] is not None and span["fixed"] is not None:
                require(version(span["introduced"]) < version(span["fixed"]))
    elif route == "exploited":
        fields(body, ("day",))
    elif route == "scans":
        fields(body, ("day", "packages"))
        require(type(body["packages"]) is list)
        seen = set()
        for item in body["packages"]:
            fields(item, ("package", "version"))
            pattern(item["package"], PACKAGE)
            pattern(item["version"], VERSION)
            require(item["package"] not in seen)
            seen.add(item["package"])
    elif route == "changes":
        fields(body, ("day",), ("criticality", "windows"))
        require("criticality" in body or "windows" in body)
        if "criticality" in body:
            integer(body["criticality"], 1, 5)
        if "windows" in body:
            windows(body["windows"])
    elif route == "plans":
        fields(body, ("day", "slots"))
        integer(body["slots"], 0, 1000)
    elif route == "tokens":
        fields(body, ("token", "day"), ("role", "team_id"))
        require(("role" in body) != ("team_id" in body))
        token(body["token"])
        if "role" in body:
            require(type(body["role"]) is str and body["role"] in ("feed", "scanner"))
        else:
            pattern(body["team_id"], ID)
    else:
        invalid()
    integer(body["day"])


def contains(advisory, ver):
    return any((start is None or ver >= start) and (end is None or ver < end)
               for start, end in advisory["bounds"])


def deadline(severity):
    return 7 if severity >= 90 else 30 if severity >= 70 else 90 if severity >= 40 else 180


class State:
    def __init__(self, initial=None):
        self.initial = copy.deepcopy(initial)
        self.day = 0
        self.callers = {}
        self.tokens = {}
        self.used_tokens = set()
        self.teams = set()
        self.deployments = {}
        self.releases = defaultdict(dict)
        self.release_order = defaultdict(list)
        self.release_intervals = {}
        self.summary_cache = None
        self.advisories = {}
        self.by_package = defaultdict(list)
        self.exposures = defaultdict(dict)
        self.plans = {}
        self.retries = {}
        if initial is not None:
            validate_reset(initial)
            for role in ("feed", "scanner", "ops"):
                self.set_token("role:" + role, initial[role + "_token"])
            for team in initial["teams"]:
                self.teams.add(team["team_id"])
                self.set_token("team:" + team["team_id"], team["token"])
            for dep in initial["deployments"]:
                self.deployments[dep["deployment_id"]] = {
                    **copy.deepcopy(dep), "packages": {}, "last_scan_day": None}

    def set_token(self, caller, value):
        old = self.callers.get(caller)
        if old is not None:
            del self.tokens[old]
        self.callers[caller] = value
        self.tokens[value] = caller
        self.used_tokens.add(value)

    def authenticate(self, authorization):
        if not authorization.startswith("Bearer ") or authorization[7:] not in self.tokens:
            raise Failure(401, "unauthenticated")
        return self.tokens[authorization[7:]]

    def route(self, method, path, caller):
        parts = path.split("/")[1:]
        route, identifier = None, None
        allowed = ()
        if len(parts) == 1:
            route = parts[0]
            if method == "POST":
                allowed = {"tokens": ("ops",), "releases": ("feed",), "advisories": ("feed",),
                           "plans": ("ops",)}.get(route, ())
            elif method == "GET":
                allowed = {"exposures": ("ops", "team"), "summary": ("ops",)}.get(route, ())
        elif len(parts) in (2, 3) and parts[0] in ("deployments", "advisories"):
            identifier = parts[1]
            if len(parts) == 2 and method == "GET":
                route = "deployment" if parts[0] == "deployments" else "advisory"
                allowed = ("ops", "team") if route == "deployment" else ("ops",)
            elif len(parts) == 3 and method == "POST":
                route = parts[2]
                if parts[0] == "deployments":
                    allowed = {"scans": ("scanner",), "changes": ("ops",)}.get(route, ())
                elif route == "exploited":
                    allowed = ("feed",)
        role = "team" if caller.startswith("team:") else caller[5:]
        if not allowed:
            raise Failure(404, "not_found")
        if role not in allowed:
            raise Failure(403, "forbidden")
        if identifier is not None:
            if parts[0] == "deployments":
                self.deployment(identifier, caller)
            elif identifier not in self.advisories:
                raise Failure(404, "not_found")
        return route, identifier

    def deployment(self, identifier, caller):
        dep = self.deployments.get(identifier)
        if dep is None or (caller.startswith("team:") and dep["team_id"] != caller[5:]):
            raise Failure(404, "not_found")
        return dep

    def deployment_json(self, dep):
        return {**dep, "packages": [{"package": p, "version": v} for p, v in sorted(dep["packages"].items())]}

    def advisory_json(self, advisory):
        return {key: value for key, value in advisory.items() if key != "bounds"}

    def refresh_exposures(self, deployment_id, day, advisory_ids=None):
        dep = self.deployments[deployment_id]
        active = self.exposures[deployment_id]
        if advisory_ids is None:
            advisory_ids = set(active)
            for package in dep["packages"]:
                advisory_ids.update(self.by_package.get(package, ()))
        for aid in advisory_ids:
            advisory = self.advisories[aid]
            text = dep["packages"].get(advisory["package"])
            if text is not None and contains(advisory, version(text)):
                if aid not in active:
                    active[aid] = (day, day + deadline(advisory["severity"]))
            else:
                active.pop(aid, None)

    def exposure_json(self, did, aid):
        opened, fix_by = self.exposures[did][aid]
        advisory = self.advisories[aid]
        return {"deployment_id": did, "advisory_id": aid, "package": advisory["package"],
                "version": self.deployments[did]["packages"][advisory["package"]],
                "opened_day": opened, "fix_by": fix_by,
                "exploited": advisory["exploited_day"] is not None, "overdue": self.day > fix_by}

    def weight(self, did, aid, day, fix_by=None):
        advisory = self.advisories[aid]
        if fix_by is None:
            fix_by = self.exposures[did][aid][1]
        return (self.deployments[did]["criticality"] * advisory["severity"]
                * (10 if advisory["exploited_day"] is not None and advisory["exploited_day"] <= day else 1)
                * (5 if day > fix_by else 1))

    def read(self, route, identifier, caller, query):
        if route == "deployment":
            return {"deployment": self.deployment_json(self.deployments[identifier])}
        if route == "advisory":
            return {"advisory": self.advisory_json(self.advisories[identifier])}
        if route == "summary":
            if self.summary_cache is not None:
                return dict(self.summary_cache)
            count = overdue = exploited = risk = 0
            bases = {aid: advisory["severity"] * (10 if advisory["exploited_day"] is not None else 1)
                     for aid, advisory in self.advisories.items()}
            exploited_ids = {aid for aid, advisory in self.advisories.items()
                             if advisory["exploited_day"] is not None}
            for did, active in self.exposures.items():
                criticality = self.deployments[did]["criticality"]
                count += len(active)
                for aid, (_, fix_by) in active.items():
                    late = self.day > fix_by
                    overdue += late
                    exploited += aid in exploited_ids
                    risk += criticality * bases[aid] * (5 if late else 1)
            self.summary_cache = {"day": self.day, "open_exposures": count, "overdue": overdue,
                                  "exploited_open": exploited, "risk": risk}
            return dict(self.summary_cache)
        require(set(query) <= {"deployment_id", "limit", "after"})
        require(all(len(v) == 1 for v in query.values()))
        did_filter = query.get("deployment_id", [None])[0]
        if did_filter is not None:
            self.deployment(did_filter, caller)
        limit_text = query.get("limit", ["100"])[0]
        require(re.fullmatch(r"[0-9]+", limit_text, re.ASCII) is not None)
        try:
            limit = int(limit_text)
        except ValueError:
            invalid()
        integer(limit, 1, 500)
        after = query.get("after", [None])[0]
        cursor = None
        if after is not None:
            require(after.count("/") == 1)
            cursor = tuple(after.split("/"))
            for part in cursor:
                pattern(part, ID)
        results = []
        for did in sorted(self.exposures):
            if did_filter is not None and did != did_filter:
                continue
            if caller.startswith("team:") and self.deployments[did]["team_id"] != caller[5:]:
                continue
            for aid in sorted(self.exposures[did]):
                if cursor is not None and (did, aid) <= cursor:
                    continue
                results.append(self.exposure_json(did, aid))
                if len(results) > limit:
                    return {"exposures": results[:limit], "has_more": True}
        return {"exposures": results, "has_more": False}

    def plan(self, day, slots):
        # Shared interval sweeps avoid deployment x release x advisory scans.
        candidates = []
        if slots == 0:
            return []
        package_profiles, group_suffixes = {}, {}
        for did, active in self.exposures.items():
            dep = self.deployments[did]
            if day % 7 not in dep["windows"] or not active:
                continue
            package_active = defaultdict(list)
            for aid in active:
                package_active[self.advisories[aid]["package"]].append(aid)
            for package, aids in package_active.items():
                current = version(dep["packages"][package])
                versions, intervals, masks = self.index_intervals(package)
                first = bisect.bisect_right(versions, current)
                if first == len(versions):
                    continue
                if package not in package_profiles:
                    bases = {aid: self.advisories[aid]["severity"] *
                             (10 if self.advisories[aid]["exploited_day"] is not None and
                              self.advisories[aid]["exploited_day"] <= day else 1)
                             for aid in self.by_package[package]}
                    baseline = [0] * (len(versions) + 1)
                    for aid, spans in intervals.items():
                        for start, end in spans:
                            baseline[start] += bases[aid]
                            baseline[end] -= bases[aid]
                    for index in range(1, len(versions)):
                        baseline[index] += baseline[index - 1]
                    package_profiles[package] = bases, baseline
                active_ids = tuple(sorted(aids))
                overdue_ids = tuple(aid for aid in active_ids if day > active[aid][1])
                group = package, active_ids, overdue_ids
                if group not in group_suffixes:
                    bases, baseline = package_profiles[package]
                    group_suffixes[group] = self.target_suffixes(
                        versions, intervals, masks, bases, baseline, active_ids, overdue_ids)
                best = group_suffixes[group][first]
                if best is not None:
                    criticality = dep["criticality"]
                    best = (best[0] * criticality, best[1] * criticality, best[2], best[3])
                    candidates.append((best, did, package))
        candidates.sort(key=lambda item: (-item[0][0], -item[0][1], -item[0][2], item[1], item[2]))
        return [{"deployment_id": did, "package": package,
                 "version": ".".join(map(str, score[3]))} for score, did, package in candidates[:slots]]

    def index_intervals(self, package):
        """Union each advisory's ranges on the numeric released-version axis."""
        if package not in self.release_intervals:
            versions = self.release_order.get(package, [])
            intervals = self.merge_intervals(package, versions)
            # A later target affecting a subset of another target's advisories
            # closes at least as many current exposures, introduces no more risk,
            # and wins version ties. The earlier target can never be selected.
            toggles = [0] * (len(versions) + 1)
            for bit, spans in enumerate(intervals.values()):
                for start, end in spans:
                    toggles[start] ^= 1 << bit
                    toggles[end] ^= 1 << bit
            masks, mask = [], 0
            for index in range(len(versions)):
                mask ^= toggles[index]
                masks.append(mask)
            retained, future_masks = [], []
            future_by_size = defaultdict(set)
            for index in range(len(versions) - 1, -1, -1):
                mask = masks[index]
                count = mask.bit_count()
                # Equal-cardinality sets dominate only when identical. Compare
                # subsets only against strictly smaller sets.
                dominated = mask in future_by_size[count] or any(
                    future & mask == future for size, values in future_by_size.items()
                    if size < count for future in values)
                if not dominated:
                    retained.append(versions[index])
                    future_masks.append(mask)
                    future_by_size[count].add(mask)
            if len(retained) < len(versions):
                versions = list(reversed(retained))
                masks = list(reversed(future_masks))
                intervals = self.merge_intervals(package, versions)
            self.release_intervals[package] = versions, intervals, masks
        return self.release_intervals[package]

    def merge_intervals(self, package, versions):
        intervals = {}
        for aid in self.by_package[package]:
            spans = []
            for start, end in self.advisories[aid]["bounds"]:
                left = 0 if start is None else bisect.bisect_left(versions, start)
                right = len(versions) if end is None else bisect.bisect_left(versions, end)
                if left < right:
                    spans.append((left, right))
            merged = []
            for left, right in sorted(spans):
                if merged and left <= merged[-1][1]:
                    merged[-1] = merged[-1][0], max(right, merged[-1][1])
                else:
                    merged.append((left, right))
            intervals[aid] = merged
        return intervals

    @staticmethod
    def target_suffixes(versions, intervals, masks, bases, baseline, active_ids, overdue_ids):
        """Best eligible score from each release index onward, without criticality.

        Existing overdue exposures keep their 5x multiplier. Newly introduced
        exposures start today, so only their baseline risk contributes.
        """
        size = len(versions)
        active_count = len(active_ids)
        base_values = {bases[aid] for aid in active_ids}
        if len(base_values) == 1:
            # Equal-weight exposure sets need only exact integer population
            # counts, avoiding interval updates for every member of the set.
            active_set, late_set = set(active_ids), set(overdue_ids)
            active_mask = late_mask = 0
            for bit, aid in enumerate(intervals):
                if aid in active_set:
                    active_mask |= 1 << bit
                if aid in late_set:
                    late_mask |= 1 << bit
            base = next(iter(base_values))
            total = base * (active_count + 4 * len(overdue_ids))
            suffix, best = [None] * (size + 1), None
            for index in range(size - 1, -1, -1):
                remaining_count = (masks[index] & active_mask).bit_count()
                closed_count = active_count - remaining_count
                if closed_count:
                    late = 4 * base * (masks[index] & late_mask).bit_count()
                    score = (total - baseline[index] - late,
                             total - base * remaining_count - late, closed_count, versions[index])
                    if best is None or score > best:
                        best = score
                suffix[index] = best
            return suffix
        active_diff, late_diff, count_diff = [0] * (size + 1), [0] * (size + 1), [0] * (size + 1)
        total = sum(bases[aid] for aid in active_ids) + 4 * sum(bases[aid] for aid in overdue_ids)
        for aid in active_ids:
            for start, end in intervals[aid]:
                active_diff[start] += bases[aid]
                active_diff[end] -= bases[aid]
                count_diff[start] += 1
                count_diff[end] -= 1
        for aid in overdue_ids:
            for start, end in intervals[aid]:
                late_diff[start] += 4 * bases[aid]
                late_diff[end] -= 4 * bases[aid]
        suffix = [None] * (size + 1)
        remaining_weight = remaining_late = remaining_count = 0
        best = None
        # Sweep backward from the empty position after the final release, so
        # prefix-risk evaluation and suffix maxima require only one traversal.
        for index in range(size - 1, -1, -1):
            remaining_weight -= active_diff[index + 1]
            remaining_late -= late_diff[index + 1]
            remaining_count -= count_diff[index + 1]
            closed_count = active_count - remaining_count
            if closed_count:
                score = (total - baseline[index] - remaining_late,
                         total - remaining_weight - remaining_late, closed_count, versions[index])
                if best is None or score > best:
                    best = score
            suffix[index] = best
        return suffix

    def can_close(self, package, current, active_ids):
        """Whether any newer released version closes any listed exposure."""
        versions, intervals, _ = self.index_intervals(package)
        first = bisect.bisect_right(versions, current)
        for aid in active_ids:
            index = first
            for start, end in intervals[aid]:
                if end <= index:
                    continue
                if start > index:
                    break
                index = end
            if index < len(versions):
                return True
        return False

    def validate_saved_plan(self, body, plan):
        """Check journaled plan invariants without repeating historical scoring."""
        fields(plan, ("day", "slots", "upgrades"))
        integer(plan["day"])
        integer(plan["slots"], 0, 1000)
        require(plan["day"] == body["day"] and plan["slots"] == body["slots"])
        require(type(plan["upgrades"]) is list and len(plan["upgrades"]) <= body["slots"])
        used = set()
        for upgrade in plan["upgrades"]:
            fields(upgrade, ("deployment_id", "package", "version"))
            pattern(upgrade["deployment_id"], ID)
            pattern(upgrade["package"], PACKAGE)
            pattern(upgrade["version"], VERSION)
            did, package = upgrade["deployment_id"], upgrade["package"]
            require(did in self.deployments and (did, package) not in used)
            used.add((did, package))
            dep = self.deployments[did]
            require(body["day"] % 7 in dep["windows"] and package in dep["packages"])
            require(upgrade["version"] in self.releases.get(package, {}))
            target = version(upgrade["version"])
            require(target > version(dep["packages"][package]))
            require(any(aid in self.exposures[did] and not contains(self.advisories[aid], target)
                        for aid in self.by_package.get(package, ())))
        if len(used) < body["slots"]:
            for did, active in self.exposures.items():
                dep = self.deployments[did]
                if body["day"] % 7 not in dep["windows"]:
                    continue
                for package in {self.advisories[aid]["package"] for aid in active}:
                    if (did, package) not in used:
                        aids = (aid for aid in active if self.advisories[aid]["package"] == package)
                        require(not self.can_close(package, version(dep["packages"][package]), aids))

    def apply(self, route, identifier, body, saved_plan=None):
        day = body["day"]
        self.summary_cache = None
        if route == "releases":
            package, text = body["package"], body["version"]
            if text in self.releases.get(package, {}):
                raise Failure(409, "already_released")
            release = dict(body)
            self.releases[package][text] = release
            bisect.insort(self.release_order[package], version(text))
            self.release_intervals.pop(package, None)
            return 201, {"release": release}
        if route == "advisories":
            aid = body["advisory_id"]
            if aid in self.advisories:
                raise Failure(409, "already_exists")
            advisory = {key: copy.deepcopy(value) for key, value in body.items() if key != "day"}
            advisory.update(published_day=day, exploited_day=None)
            advisory["bounds"] = [(version(r["introduced"]) if r["introduced"] is not None else None,
                                     version(r["fixed"]) if r["fixed"] is not None else None) for r in body["ranges"]]
            self.advisories[aid] = advisory
            self.by_package[body["package"]].append(aid)
            self.release_intervals.pop(body["package"], None)
            for did in self.deployments:
                self.refresh_exposures(did, day, (aid,))
            return 201, {"advisory": self.advisory_json(advisory)}
        if route == "exploited":
            advisory = self.advisories[identifier]
            if advisory["exploited_day"] is not None:
                raise Failure(409, "already_exploited")
            advisory["exploited_day"] = day
            return 200, {"advisory": self.advisory_json(advisory)}
        if route == "scans":
            if any(item["version"] not in self.releases.get(item["package"], {}) for item in body["packages"]):
                raise Failure(409, "unknown_release")
            dep = self.deployments[identifier]
            dep["packages"] = {item["package"]: item["version"] for item in body["packages"]}
            dep["last_scan_day"] = day
            self.refresh_exposures(identifier, day)
            return 200, {"deployment": self.deployment_json(dep)}
        if route == "changes":
            dep = self.deployments[identifier]
            for key in ("windows", "criticality"):
                if key in body:
                    dep[key] = copy.deepcopy(body[key])
            return 200, {"deployment": self.deployment_json(dep)}
        if route == "tokens":
            if "team_id" in body and body["team_id"] not in self.teams:
                raise Failure(404, "not_found")
            if body["token"] in self.used_tokens:
                raise Failure(409, "token_taken")
            field = "role" if "role" in body else "team_id"
            caller = "role:" + body[field] if field == "role" else "team:" + body[field]
            self.set_token(caller, body["token"])
            return 200, {"token": {field: body[field], "day": day}}
        if route == "plans":
            if day in self.plans:
                raise Failure(409, "already_planned")
            if saved_plan is None:
                plan = {"day": day, "slots": body["slots"], "upgrades": self.plan(day, body["slots"])}
            else:
                self.validate_saved_plan(body, saved_plan)
                plan = copy.deepcopy(saved_plan)
            self.plans[day] = plan
            return 201, {"plan": plan}
        raise AssertionError(route)

    def write(self, caller, path, key, raw, saved_plan=None):
        """Return status/body and a journal entry, or None for a replay/early error.

        Authentication happens in the adapter. Validation order is explicit here.
        Responses are copied before caching so later mutations cannot rewrite them.
        """
        valid_key = type(key) is str and 1 <= len(key) <= 200
        existing = self.retries.get((caller, key)) if valid_key else None
        try:
            route, identifier = self.route("POST", path, caller)
            route_failure = None
        except Failure as failure:
            route_failure = failure
        try:
            body = parse_json(raw)
            signature = canonical(body)
        except Failure as failure:
            body, signature = None, "raw:" + base64.b64encode(raw).decode("ascii")
            parse_failure = failure
        else:
            parse_failure = None
        try:
            if route_failure:
                raise route_failure
            if parse_failure:
                raise parse_failure
            validate_body(route, body)
            require(valid_key)
        except Failure as failure:
            status, response = failure.status, failure.body
            if not valid_key or existing is not None:
                return status, response, None
        else:
            if existing is not None:
                if existing["path"] != path or existing["signature"] != signature:
                    raise Failure(409, "idempotency_key_reuse")
                return existing["status"], copy.deepcopy(existing["response"]), None
            try:
                if body["day"] < self.day:
                    raise Failure(409, "stale_time")
                status, response = self.apply(route, identifier, body, saved_plan)
                self.day = max(self.day, body["day"])
            except Failure as failure:
                status, response = failure.status, failure.body
        record = {"caller": caller, "path": path, "key": key,
                  "raw": base64.b64encode(raw).decode("ascii"),
                  "signature": signature, "status": status, "response": copy.deepcopy(response)}
        self.retries[caller, key] = record
        return status, response, record


def replay(initial, records):
    state = State(initial)
    require(type(records) is list)
    for record in records:
        fields(record, ("caller", "path", "key", "raw", "signature", "status", "response"))
        require(type(record["caller"]) is str and record["caller"] in state.callers)
        require(type(record["path"]) is str and type(record["key"]) is str and type(record["raw"]) is str)
        try:
            raw = base64.b64decode(record["raw"], validate=True)
            saved_plan = None
            if record["path"] == "/plans" and record["status"] == 201:
                fields(record["response"], ("plan",))
                saved_plan = record["response"]["plan"]
                require(type(saved_plan) is dict)
            _, _, actual = state.write(record["caller"], record["path"], record["key"], raw, saved_plan)
        except (ValueError, TypeError, Failure, RecursionError):
            invalid()
        require(actual is not None and canonical(actual) == canonical(record))
    return state


def export_document(initial, records):
    payload = {"format": "exposure-stage-1-journal-v1", "initial": initial, "records": records}
    return {"payload": payload, "sha256": hashlib.sha256(canonical(payload).encode("ascii")).hexdigest()}


def import_document(document):
    fields(document, ("payload", "sha256"))
    payload = document["payload"]
    fields(payload, ("format", "initial", "records"))
    require(payload["format"] == "exposure-stage-1-journal-v1")
    require(type(document["sha256"]) is str)
    require(hashlib.sha256(canonical(payload).encode("ascii")).hexdigest() == document["sha256"])
    return replay(payload["initial"], payload["records"])
