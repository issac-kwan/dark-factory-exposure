"""Complete finite-domain search for legal simultaneous dependency bundles."""
import bisect


class BundleMixin:
    def requirements(self, key, text):
        from domain import version
        release = self.releases[key][version(key[0], text)]
        return [( (key[0], item["package"]),
                  version(key[0], item["range"]["introduced"]) if item["range"]["introduced"] is not None else None,
                  version(key[0], item["range"]["fixed"]) if item["range"]["fixed"] is not None else None)
                for item in release.get("requires", [])]

    def group(self, did, key, target):
        return key, target, did if key[0] == "plain" else ""

    def bundle(self, did, target_key, target, chosen, groups, slots):
        from domain import version
        dep = self.deployments[did]
        current = {key: version(key[0], text) for key, text in dep["packages"].items()}
        domains, rules, edges = {}, {}, set()
        for key, now in current.items():
            fixed = chosen.get((did, key))
            domains[key] = [fixed] if fixed is not None else [now] + self.release_order[key][bisect.bisect_right(self.release_order[key], now):]
            for value in domains[key]:
                rules[key, value] = self.requirements(key, self.releases[key][value]["version"])
                edges.update((key, other) for other, _, _ in rules[key, value] if other in current)
            domains[key] = [value for value in domains[key] if value == now or
                all(other in current for other, _, _ in rules[key, value])]
        if target not in domains[target_key]:
            return None
        domains[target_key] = [target]

        def holds(source, left, other, right):
            if left == current[source] and right == current[other]:
                return True
            return all((start is None or start <= right) and (end is None or right < end)
                       for key, start, end in rules[source, left] if key == other)

        def search(values):
            while True:
                if any(not domain for domain in values.values()):
                    return None
                minimum = len(groups)
                for key, domain in values.items():
                    minimum += min(int(value != current[key] and self.group(did, key, value) not in groups)
                                   for value in domain)
                if minimum > slots:
                    return None
                changed = False
                for source, other in edges:
                    left = [a for a in values[source] if any(holds(source, a, other, b) for b in values[other])]
                    right = [b for b in values[other] if any(holds(source, a, other, b) for a in left)]
                    if left != values[source] or right != values[other]:
                        values[source], values[other] = left, right
                        changed = True
                if not changed:
                    break
            remaining = [key for key, domain in values.items() if len(domain) > 1]
            if not remaining:
                return {key: domain[0] for key, domain in values.items() if domain[0] != current[key]}
            key = min(remaining, key=lambda key: (len(values[key]), key))
            for value in values[key]:
                result = search({item: [value] if item == key else domain[:] for item, domain in values.items()})
                if result is not None:
                    return result
            return None
        return search(domains)

    def plan(self, day, slots):
        from domain import contains, version
        if not any(release.get("requires") for releases in self.releases.values() for release in releases.values()):
            return self.independent_plan(day, slots)
        chosen, groups = {}, set()
        while len(groups) < slots:
            found = False
            for did, key, aids in self.eligible(day, chosen):
                now = version(key[0], self.deployments[did]["packages"][key])
                for target in self.release_order[key][bisect.bisect_right(self.release_order[key], now):]:
                    if not any(not contains(self.advisories[aid], target) for aid in aids):
                        continue
                    bundle = self.bundle(did, key, target, chosen, groups, slots)
                    if bundle is None:
                        continue
                    for package, value in bundle.items():
                        chosen[did, package] = value
                        groups.add(self.group(did, package, value))
                    found = True
                    break
                if found:
                    break
            if not found:
                break
        return [{"deployment_id": did, "ecosystem": key[0], "package": key[1],
                 "version": self.releases[key][value]["version"]}
                for (did, key), value in sorted(chosen.items())]

    def validate_saved_plan(self, body, plan):
        from domain import fields, integer, package_key, pattern, ID, require, version, contains
        fields(plan, ("day", "slots", "upgrades"))
        integer(plan["day"]); integer(plan["slots"], 0, 1000)
        require(plan["day"] == body["day"] and plan["slots"] == body["slots"])
        require(type(plan["upgrades"]) is list)
        chosen, groups = {}, set()
        for row in plan["upgrades"]:
            fields(row, ("deployment_id", "ecosystem", "package", "version"))
            did, key = row["deployment_id"], package_key(row)
            pattern(did, ID)
            require(did in self.deployments and (did, key) not in chosen)
            dep = self.deployments[did]
            require(key in dep["packages"] and body["day"] % 7 in dep["windows"] and not self.frozen(did, body["day"]))
            value = version(key[0], row["version"])
            require(value in self.releases.get(key, {}) and (key, value) not in self.yanked)
            require(row["version"] == self.releases[key][value]["version"])
            require(version(key[0], dep["packages"][key]) < value)
            chosen[did, key] = value
            groups.add(self.group(did, key, value))
        require(len(groups) <= body["slots"])
        for did in {did for did, _ in chosen}:
            dep = self.deployments[did]
            for key, text in dep["packages"].items():
                value = chosen.get((did, key), version(key[0], text))
                release_text = self.releases[key][value]["version"]
                for other, start, end in self.requirements(key, release_text):
                    if (did, key) in chosen or (did, other) in chosen:
                        require(other in dep["packages"])
                        other_value = chosen.get((did, other), version(other[0], dep["packages"][other]))
                        require((start is None or start <= other_value) and (end is None or other_value < end))
        if len(groups) < body["slots"]:
            for did, key, aids in self.eligible(body["day"], chosen):
                now = version(key[0], self.deployments[did]["packages"][key])
                for value in self.release_order[key][bisect.bisect_right(self.release_order[key], now):]:
                    if any(not contains(self.advisories[aid], value) for aid in aids):
                        require(self.bundle(did, key, value, chosen, groups, body["slots"]) is None)
