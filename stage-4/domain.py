"""Stage 4 contract validation and durable replay with isolated prior engines."""
import base64
import bisect
import copy
import hashlib
from collections import defaultdict

import legacy_domain as legacy
import stage2_domain as prior
from history import HistoryMixin
from bundles import BundleMixin
from temporal import TemporalMixin
from legacy_domain import (Failure, ID, PACKAGE, canonical, deadline, fields,
                           integer, invalid, parse_json, pattern, require, validate_reset)
from versions import ECOSYSTEMS, parse


def ecosystem(body):
    value = body.get("ecosystem", "plain")
    require(type(value) is str and value in ECOSYSTEMS)
    return value


def package_key(body):
    pattern(body["package"], PACKAGE)
    return ecosystem(body), body["package"]


def version(eco, text):
    require(type(text) is str)
    try:
        return parse(eco, text)
    except ValueError:
        invalid()


def validate_body(route, body):
    if route == "amendments":
        fields(body, ("day",), ("ranges", "severity"))
        require("ranges" in body or "severity" in body)
        if "severity" in body:
            integer(body["severity"], 0, 100)
        if "ranges" in body:
            require(type(body["ranges"]) is list and 1 <= len(body["ranges"]) <= 10)
            for span in body["ranges"]:
                fields(span, ("introduced", "fixed"))
                require(all(text is None or type(text) is str for text in span.values()))
    elif route == "withdrawal":
        fields(body, ("day",))
    elif route == "exploited":
        fields(body, ("day",), ("since",))
        integer(body["day"])
        if "since" in body:
            integer(body["since"], 0, body["day"])
    elif route == "acceptances":
        fields(body, ("day", "deployment_id", "advisory_id", "until"))
        pattern(body["deployment_id"], ID)
        pattern(body["advisory_id"], ID)
        integer(body["day"])
        integer(body["until"], body["day"])
    elif route in ("releases", "yanks"):
        fields(body, ("package", "version", "day"), ("ecosystem", "requires") if route == "releases" else ("ecosystem",))
        if route == "releases":
            validate_requires(body)
        eco, _ = package_key(body)
        version(eco, body["version"])
    elif route == "advisories":
        fields(body, ("advisory_id", "package", "ranges", "severity", "likelihood", "day"), ("ecosystem",))
        eco, _ = package_key(body)
        pattern(body["advisory_id"], ID)
        integer(body["severity"], 0, 100)
        integer(body["likelihood"], 0, 1000)
        require(type(body["ranges"]) is list and 1 <= len(body["ranges"]) <= 10)
        for span in body["ranges"]:
            fields(span, ("introduced", "fixed"))
            for text in span.values():
                if text is not None:
                    version(eco, text)
            if span["introduced"] is not None and span["fixed"] is not None:
                require(version(eco, span["introduced"]) < version(eco, span["fixed"]))
    elif route == "scans":
        fields(body, ("day", "packages"))
        require(type(body["packages"]) is list)
        seen = set()
        for item in body["packages"]:
            fields(item, ("package", "version"), ("ecosystem",))
            key = package_key(item)
            version(key[0], item["version"])
            require(key not in seen)
            seen.add(key)
    elif route == "freezes":
        fields(body, ("deployment_id", "from", "until", "day"))
        pattern(body["deployment_id"], ID)
        integer(body["day"])
        integer(body["from"], body["day"])
        integer(body["until"], body["from"])
    else:
        legacy.validate_body(route, body)
    integer(body["day"])


def validate_requires(body):
    items = body.get("requires", [])
    require(type(items) is list and len(items) <= 10)
    eco, own = package_key(body)
    seen = {own}
    for item in items:
        fields(item, ("package", "range"))
        pattern(item["package"], PACKAGE)
        require(item["package"] not in seen)
        seen.add(item["package"])
        span = item["range"]
        fields(span, ("introduced", "fixed"))
        left = version(eco, span["introduced"]) if span["introduced"] is not None else None
        right = version(eco, span["fixed"]) if span["fixed"] is not None else None
        require(left is None or right is None or left < right)


def contains(advisory, ver):
    return any((start is None or start <= ver) and (end is None or ver < end)
               for start, end in advisory["bounds"])


class BaseState(HistoryMixin, BundleMixin, legacy.State):
    def __init__(self, initial=None):
        super().__init__(initial)
        self.legacy_document = None
        self.freezes = defaultdict(list)
        self.yanked = set()
        self.import_records = []
        self.init_history()
        self.init_temporal()

    def route(self, method, path, caller):
        if method == "POST" and path in ("/yanks", "/freezes"):
            allowed = ("role:feed",) if path == "/yanks" else ("role:ops",)
            if caller not in allowed and not (path == "/freezes" and caller.startswith("team:")):
                raise Failure(403, "forbidden")
            return path[1:], None
        return super().route(method, path, caller)

    def deployment_json(self, dep):
        return {**dep, "packages": [{"ecosystem": eco, "package": name, "version": text}
                for (eco, name), text in sorted(dep["packages"].items())]}

    def refresh_exposures(self, did, day, advisory_ids=None):
        dep, active = self.deployments[did], self.exposures[did]
        if advisory_ids is None:
            advisory_ids = set(active)
            for key in dep["packages"]:
                advisory_ids.update(self.by_package.get(key, ()))
        for aid in advisory_ids:
            advisory = self.advisories[aid]
            text = dep["packages"].get((advisory["ecosystem"], advisory["package"]))
            if text is not None and contains(advisory, version(advisory["ecosystem"], text)):
                if aid not in active:
                    active[aid] = day, day + deadline(advisory["severity"])
                    self.exposure_history[did][aid].append([day, active[aid][1], None])
            else:
                if aid in active:
                    self.exposure_history[did][aid][-1][2] = day
                    active.pop(aid)

    def current_exposure_json(self, did, aid):
        advisory = self.advisories[aid]
        opened, fix_by = self.exposures[did][aid]
        return {"deployment_id": did, "advisory_id": aid, "ecosystem": advisory["ecosystem"],
                "package": advisory["package"], "version": self.deployments[did]["packages"][
                    advisory["ecosystem"], advisory["package"]], "opened_day": opened, "fix_by": fix_by,
                "exploited": advisory["exploited_day"] is not None, "overdue": self.day > fix_by}

    def current_read(self, route, identifier, caller, query):
        if route != "exposures":
            return legacy.State.read(self, route, identifier, caller, query)
        require(set(query) <= {"deployment_id", "limit", "after", "ecosystem"})
        require(all(len(values) == 1 for values in query.values()))
        did_filter = query.get("deployment_id", [None])[0]
        if did_filter is not None:
            self.deployment(did_filter, caller)
        eco_filter = query.get("ecosystem", [None])[0]
        if eco_filter is not None:
            require(eco_filter in ECOSYSTEMS)
        text = query.get("limit", ["100"])[0]
        require(text.isascii() and text.isdigit())
        limit = int(text)
        integer(limit, 1, 500)
        cursor = query.get("after", [None])[0]
        if cursor is not None:
            require(cursor.count("/") == 1)
            cursor = tuple(cursor.split("/"))
            for part in cursor:
                pattern(part, ID)
        rows = []
        for did in sorted(self.exposures):
            if did_filter is not None and did != did_filter:
                continue
            if caller.startswith("team:") and self.deployments[did]["team_id"] != caller[5:]:
                continue
            for aid in sorted(self.exposures[did]):
                if cursor is not None and (did, aid) <= cursor:
                    continue
                if eco_filter is not None and self.advisories[aid]["ecosystem"] != eco_filter:
                    continue
                rows.append(self.exposure_json(did, aid))
                if len(rows) > limit:
                    return {"exposures": rows[:limit], "has_more": True}
        return {"exposures": rows, "has_more": False}

    def frozen(self, did, day):
        return any(start <= day <= end for start, end in self.freezes.get(did, ()))

    def eligible(self, day, excluded=()):
        for did, active in self.exposures.items():
            dep = self.deployments[did]
            if day % 7 not in dep["windows"] or self.frozen(did, day):
                continue
            # Saved-plan underfill checks need only unselected pairs. Gather
            # their active advisories through the package index rather than
            # regrouping every exposure, including already selected packages.
            for key in dep["packages"]:
                if (did, key) in excluded:
                    continue
                aids = tuple(sorted(aid for aid in self.by_package.get(key, ()) if aid in active))
                if aids:
                    yield did, key, aids

    def independent_plan(self, day, slots):
        if slots == 0:
            return []
        profiles, suffixes, groups, eligible = {}, {}, {}, defaultdict(list)
        for did, key, aids in self.eligible(day):
            dep = self.deployments[did]
            current = version(key[0], dep["packages"][key])
            versions, intervals, masks = self.index_intervals(key)
            first = bisect.bisect_right(versions, current)
            if first == len(versions):
                continue
            if key not in profiles:
                bases = {aid: self.advisories[aid]["severity"] *
                         (10 if self.advisories[aid]["exploited_day"] is not None else 1)
                         for aid in self.by_package[key]}
                baseline = [0] * (len(versions) + 1)
                for aid, spans in intervals.items():
                    for start, end in spans:
                        baseline[start] += bases[aid]
                        baseline[end] -= bases[aid]
                for index in range(1, len(versions)):
                    baseline[index] += baseline[index - 1]
                bits = {aid: 1 << bit for bit, aid in enumerate(intervals)}
                profiles[key] = bases, baseline, bits, dict(zip(versions, masks))
            bases, baseline, bits, target_masks = profiles[key]
            overdue = tuple(aid for aid in aids if day > self.exposures[did][aid][1])
            signature = key, aids, overdue
            if signature not in suffixes:
                suffixes[signature] = self.target_suffixes(versions, intervals, masks, bases, baseline, aids, overdue)
            score = suffixes[signature][first]
            if score is None:
                continue
            active_mask = sum(bits[aid] for aid in aids)
            eligible[key].append((did, current, active_mask))
            target = score[3]
            group_key = key, target, did if key[0] == "plain" else ""
            group = groups.setdefault(group_key, [0, 0, 0])
            criticality = dep["criticality"]
            group[0] += score[0] * criticality
            group[1] += score[1] * criticality
            group[2] += score[2]
        ordered = sorted(groups, key=lambda group: (-groups[group][0], -groups[group][1],
                         -groups[group][2], group[0], self.releases[group[0]][group[1]]["version"], group[2]))
        done, upgrades, used = set(), [], 0
        for key, target, plain_did in ordered:
            target_mask = profiles[key][3][target]
            joining = [(did, key) for did, current, mask in eligible[key]
                       if (not plain_did or did == plain_did) and (did, key) not in done
                       and current < target and mask & ~target_mask]
            if not joining:
                continue
            if used == slots:
                break
            used += 1
            for did, _ in joining:
                done.add((did, key))
                upgrades.append({"deployment_id": did, "ecosystem": key[0], "package": key[1],
                                 "version": self.releases[key][target]["version"]})
        return upgrades

    def independent_validate_saved_plan(self, body, plan):
        fields(plan, ("day", "slots", "upgrades"))
        integer(plan["day"])
        integer(plan["slots"], 0, 1000)
        require(plan["day"] == body["day"] and plan["slots"] == body["slots"])
        require(type(plan["upgrades"]) is list)
        done, slot_groups = set(), set()
        for upgrade in plan["upgrades"]:
            fields(upgrade, ("deployment_id", "ecosystem", "package", "version"))
            pattern(upgrade["deployment_id"], ID)
            key = package_key(upgrade)
            target = version(key[0], upgrade["version"])
            did = upgrade["deployment_id"]
            require(did in self.deployments and (did, key) not in done)
            dep = self.deployments[did]
            require(key in dep["packages"] and body["day"] % 7 in dep["windows"])
            require(not self.frozen(did, body["day"]))
            require(target in self.releases.get(key, {}) and (key, target) not in self.yanked)
            require(upgrade["version"] == self.releases[key][target]["version"])
            require(version(key[0], dep["packages"][key]) < target)
            require(any(self.advisories[aid]["ecosystem"] == key[0] and
                        self.advisories[aid]["package"] == key[1] and not contains(self.advisories[aid], target)
                        for aid in self.exposures[did]))
            done.add((did, key))
            slot_groups.add((key, target, did if key[0] == "plain" else ""))
        require(len(slot_groups) <= body["slots"])
        if len(slot_groups) < body["slots"]:
            for did, key, aids in self.eligible(body["day"], done):
                if (did, key) not in done:
                    current = version(key[0], self.deployments[did]["packages"][key])
                    require(not self.can_close(key, current, aids))

    def apply(self, route, identifier, body, saved_plan=None, caller=None):
        day = body["day"]
        if route == "releases":
            key, ver = package_key(body), version(ecosystem(body), body["version"])
            if ver in self.releases.get(key, {}):
                raise Failure(409, "already_released")
            release = {**body, "ecosystem": key[0], "requires": copy.deepcopy(body.get("requires", []))}
            self.releases[key][ver] = release
            bisect.insort(self.release_order[key], ver)
            self.release_intervals.pop(key, None)
            response_release = copy.deepcopy(release)
            result = 201, {"release": response_release}
        elif route == "advisories":
            aid, key = body["advisory_id"], package_key(body)
            if aid in self.advisories:
                raise Failure(409, "already_exists")
            advisory = {name: copy.deepcopy(value) for name, value in body.items() if name != "day"}
            advisory.update(ecosystem=key[0], published_day=day, exploited_day=None)
            advisory["bounds"] = [(version(key[0], span["introduced"]) if span["introduced"] is not None else None,
                                  version(key[0], span["fixed"]) if span["fixed"] is not None else None)
                                 for span in body["ranges"]]
            self.advisories[aid] = advisory
            self.by_package[key].append(aid)
            self.release_intervals.pop(key, None)
            for did in self.deployments:
                self.refresh_exposures(did, day, (aid,))
            result = 201, {"advisory": self.advisory_json(advisory)}
        elif route == "scans":
            packages = {package_key(item): item["version"] for item in body["packages"]}
            if any(version(key[0], text) not in self.releases.get(key, {}) for key, text in packages.items()):
                raise Failure(409, "unknown_release")
            dep = self.deployments[identifier]
            dep["packages"], dep["last_scan_day"] = packages, day
            self.refresh_exposures(identifier, day)
            result = 200, {"deployment": self.deployment_json(dep)}
        elif route == "yanks":
            key, ver = package_key(body), version(ecosystem(body), body["version"])
            if ver not in self.releases.get(key, {}):
                raise Failure(409, "unknown_release")
            if (key, ver) in self.yanked:
                raise Failure(409, "already_yanked")
            self.yanked.add((key, ver))
            self.release_order[key].remove(ver)
            self.release_intervals.pop(key, None)
            result = 200, {"yank": {"ecosystem": key[0], "package": key[1],
                                    "version": self.releases[key][ver]["version"], "day": day}}
        elif route == "freezes":
            self.deployment(body["deployment_id"], caller or "role:ops")
            self.freezes[body["deployment_id"]].append((body["from"], body["until"]))
            result = 201, {"freeze": dict(body)}
        elif route == "plans":
            if day in self.plans:
                raise Failure(409, "already_planned")
            if saved_plan is not None:
                self.validate_saved_plan(body, saved_plan)
                plan = copy.deepcopy(saved_plan)
            else:
                plan = {"day": day, "slots": body["slots"], "upgrades": self.plan(day, body["slots"])}
            self.plans[day] = plan
            result = 201, {"plan": plan}
        else:
            result = super().apply(route, identifier, body, saved_plan)
        self.summary_cache = None
        self.history_views.clear()
        if route in ("scans", "changes"):
            self.remember_deployment(identifier, day)
        return result

    def write(self, caller, path, key, raw, saved_plan=None):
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
            parse_failure = None
        except Failure as failure:
            body, signature = None, "raw:" + base64.b64encode(raw).decode("ascii")
            parse_failure = failure
        try:
            if route_failure:
                raise route_failure
            if parse_failure:
                raise parse_failure
            validate_body(route, body)
            if route == "amendments" and "ranges" in body:
                validate_ranges(self.advisories[identifier]["ecosystem"], body["ranges"])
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
                lower = max(self.scan_floor, self.day - 14) if route == "scans" else self.day
                if body["day"] < lower:
                    raise Failure(409, "stale_time")
                status, response = self.apply(route, identifier, body, saved_plan, caller)
                self.day = max(self.day, body["day"])
            except Failure as failure:
                status, response = failure.status, failure.body
        record = {"caller": caller, "path": path, "key": key, "raw": base64.b64encode(raw).decode("ascii"),
                  "signature": signature, "status": status, "response": copy.deepcopy(response)}
        self.retries[caller, key] = record
        return status, response, record


def replay(initial, records, legacy_document=None):
    state = upgrade_prior(legacy_document) if legacy_document is not None else State(initial)
    require(canonical(state.initial) == canonical(initial))
    require(type(records) is list)
    for record in records:
        fields(record, ("caller", "path", "key", "raw", "signature", "status", "response"))
        require(type(record["caller"]) is str and record["caller"] in state.callers)
        require(all(type(record[name]) is str for name in ("path", "key", "raw")))
        try:
            raw = base64.b64decode(record["raw"], validate=True)
            saved_plan = None
            if record["path"] == "/plans" and record["status"] == 201:
                fields(record["response"], ("plan",))
                saved_plan = record["response"]["plan"]
                require(type(saved_plan) is dict)
            _, _, actual = state.write(record["caller"], record["path"], record["key"], raw, saved_plan)
        except (Failure, ValueError, TypeError, RecursionError):
            invalid()
        require(actual is not None and canonical(actual) == canonical(record))
    state.import_records = records
    return state


def export_document(initial, records, legacy_document=None):
    payload = {"format": "exposure-stage-4-journal-v1", "initial": initial,
               "legacy": legacy_document, "records": records}
    return {"payload": payload, "sha256": hashlib.sha256(canonical(payload).encode("ascii")).hexdigest()}


def import_document(document):
    fields(document, ("payload", "sha256"))
    payload = document["payload"]
    require(type(payload) is dict)
    if payload.get("format") in ("exposure-stage-1-journal-v1", "exposure-stage-2-journal-v1", "exposure-stage-3-journal-v1"):
        return upgrade_prior(document)
    fields(payload, ("format", "initial", "legacy", "records"))
    require(payload["format"] == "exposure-stage-4-journal-v1")
    require(type(document["sha256"]) is str)
    require(hashlib.sha256(canonical(payload).encode("ascii")).hexdigest() == document["sha256"])
    return replay(payload["initial"], payload["records"], payload["legacy"])


def upgrade_prior(document):
    import stage3_domain
    old = stage3_domain.import_document(document)
    state = State(old.initial)
    # Replay old requests through their original engine, collecting moment indexes
    # separately. Completed retries are copied unchanged from the original engine.
    payload = document["payload"]
    if payload["format"] == "exposure-stage-3-journal-v1":
        engine = stage3_domain.upgrade_prior(payload["legacy"]) if payload["legacy"] is not None else stage3_domain.State(payload["initial"])
        seed_temporal(state, engine)
        for record in payload["records"]:
            raw = base64.b64decode(record["raw"])
            if record["status"] < 300:
                body = parse_json(raw)
                route, identifier = engine.route("POST", record["path"], record["caller"])
            engine.write(record["caller"], record["path"], record["key"], raw,
                         record["response"]["plan"] if record["path"] == "/plans" and record["status"] == 201 else None)
            if record["status"] < 300:
                capture_prior(state, engine, route, identifier, body)
    else:
        seed_temporal(state, old)
    for name in ("day", "callers", "tokens", "used_tokens", "teams", "deployments", "releases",
                 "release_order", "by_package", "advisories", "plans", "retries", "freezes", "yanked"):
        setattr(state, name, copy.deepcopy(getattr(old, name)))
    state.legacy_document = copy.deepcopy(document)
    state.import_records = []
    state.history_floor = old.history_floor
    state.scan_floor = state.known_floor = old.day
    for advisory in state.advisories.values():
        advisory.update(amended_day=None, withdrawn_day=None)
    for did in state.deployments:
        state.rebuild(did)
    return state


def seed_temporal(state, old):
    state.base_deployments = copy.deepcopy(old.deployments)
    state.history_floor = old.history_floor
    state.base_openings = {(did, aid): opened for did, active in old.exposures.items()
                           for aid, (opened, _) in active.items()}
    for did, dep in old.deployments.items():
        if dep["last_scan_day"] is not None:
            state.scan_events[did].append((old.day, 0, copy.deepcopy(dep["packages"])))
    for aid, advisory in old.advisories.items():
        state.advisory_events[aid].append((old.day, 0, copy.deepcopy(advisory)))
    state.advisories = copy.deepcopy(old.advisories)
    state.by_package = copy.deepcopy(old.by_package)


def capture_prior(state, engine, route, identifier, body):
    state.sequence += 1
    seq, day = state.sequence, body["day"]
    state.accepted_days.append((engine.day, seq))
    if route == "scans":
        state.scan_events[identifier].append((day, seq, copy.deepcopy(engine.deployments[identifier]["packages"])))
    elif route == "changes":
        state.change_events[identifier].append((day, seq, {key: copy.deepcopy(body[key]) for key in ("criticality", "windows") if key in body}))
    elif route in ("advisories", "exploited"):
        aid = body["advisory_id"] if route == "advisories" else identifier
        state.advisory_events[aid].append((day, seq, copy.deepcopy(engine.advisories[aid])))


def validate_ranges(eco, ranges):
    require(type(ranges) is list and 1 <= len(ranges) <= 10)
    for span in ranges:
        fields(span, ("introduced", "fixed"))
        left = version(eco, span["introduced"]) if span["introduced"] is not None else None
        right = version(eco, span["fixed"]) if span["fixed"] is not None else None
        require(left is None or right is None or left < right)


class State(TemporalMixin, BaseState):
    """Stage 4 service with frozen prior-stage replay engines."""
