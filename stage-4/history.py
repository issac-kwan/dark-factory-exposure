"""Indexed deployment revisions and exposure intervals; no journal replay on reads."""
import bisect
import copy
from collections import defaultdict


class HistoryMixin:
    def init_history(self, floor=0):
        self.history_floor = floor
        self.deployment_history = {}
        self.exposure_history = defaultdict(lambda: defaultdict(list))
        self.history_views = {}
        self.via_cache = {}
        for did in self.deployments:
            self.remember_deployment(did, floor)
            for aid, (opened, due) in self.exposures[did].items():
                self.exposure_history[did][aid].append([opened, due, None])

    def remember_deployment(self, did, day):
        revisions = self.deployment_history.setdefault(did, [])
        row = (day, copy.deepcopy(self.deployments[did]))
        if revisions and revisions[-1][0] == day:
            revisions[-1] = row
        else:
            revisions.append(row)
        self.via_cache.pop(did, None)

    def via(self, did, key):
        if did not in self.via_cache:
            dep = self.deployments[did]
            graph = {package: [] for package in dep["packages"]}
            incoming = set()
            for package, text in dep["packages"].items():
                for target, _, _ in self.requirements(package, text):
                    if target in graph:
                        graph[package].append(target)
                        incoming.add(target)
            paths = {package: set() for package in graph}
            for root in graph.keys() - incoming:
                visited, pending = set(), [root]
                while pending:
                    package = pending.pop()
                    if package in visited:
                        continue
                    visited.add(package)
                    paths[package].add(root[1])
                    pending.extend(graph[package])
            self.via_cache[did] = {package: sorted(roots) for package, roots in paths.items()}
        return self.via_cache[did].get(key, [])

    def exposure_json(self, did, aid):
        result = self.current_exposure_json(did, aid)
        result["via"] = self.via(did, (result["ecosystem"], result["package"]))
        return result

    def historical_view(self, day):
        if day in self.history_views:
            return self.history_views[day]
        view = copy.copy(self)
        view.day, view.summary_cache, view.via_cache = day, None, {}
        view.deployments, view.exposures = {}, defaultdict(dict)
        for did, revisions in self.deployment_history.items():
            index = bisect.bisect_right(revisions, day, key=lambda row: row[0]) - 1
            view.deployments[did] = revisions[index][1]
        for did, advisories in self.exposure_history.items():
            for aid, intervals in advisories.items():
                index = bisect.bisect_right(intervals, day, key=lambda row: row[0]) - 1
                if index >= 0:
                    opened, due, closed = intervals[index]
                    if closed is None or day < closed:
                        view.exposures[did][aid] = opened, due
        view.advisories = {aid: {**advisory, "exploited_day": advisory["exploited_day"]
            if advisory["exploited_day"] is not None and advisory["exploited_day"] <= day else None}
            for aid, advisory in self.advisories.items()}
        if len(self.history_views) == 2:
            self.history_views.pop(next(iter(self.history_views)))
        self.history_views[day] = view
        return view

    def read(self, route, identifier, caller, query):
        from legacy_domain import require
        if route not in ("exposures", "deployment", "summary"):
            return self.current_read(route, identifier, caller, query)
        allowed = {"as_of"}
        if route == "exposures":
            allowed |= {"deployment_id", "ecosystem", "limit", "after"}
        require(set(query) <= allowed and all(len(values) == 1 for values in query.values()))
        rest = {name: values for name, values in query.items() if name != "as_of"}
        # All existing exposure filters, limit and cursor failures precede as_of.
        current = self.current_read(route, identifier, caller, rest)
        if "as_of" not in query:
            return current
        text = query["as_of"][0]
        require(text.isascii() and text.isdigit())
        day = int(text)
        require(self.history_floor <= day <= self.day)
        return self.historical_view(day).current_read(route, identifier, caller, rest)
