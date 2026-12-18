import unittest
import itertools
import random

import test_service as cases


class Stage3Tests(unittest.TestCase):
    setUp = cases.ServiceTests.setUp
    tearDown = cases.ServiceTests.tearDown
    call = cases.ServiceTests.call
    post = cases.ServiceTests.post

    def test_small_bundle_oracle(self):
        from domain import State, version
        rng = random.Random(34127)
        for trial in range(24):
            state = State(cases.RESET)
            eco = rng.choice(("plain", "wren", "heron", "crane"))
            names = ("a", "b", "c")
            requirements = {}
            for name in names:
                for number in range(3):
                    text = "%d.0.0" % number
                    items = []
                    if rng.choice((True, False)):
                        other = rng.choice([item for item in names if item != name])
                        start = rng.randrange(3)
                        items = [self.requirement(other, "%d.0.0" % start)]
                    requirements[name, number] = items
                    state.apply("releases", None, {"ecosystem": eco, "package": name,
                        "version": text, "requires": items, "day": 0})
                state.apply("advisories", None, {"advisory_id": name, "ecosystem": eco,
                    "package": name, "ranges": [{"introduced": None, "fixed": "2.0.0"}],
                    "severity": 0, "likelihood": 0, "day": 0})
            state.apply("scans", "d1", {"day": 0, "packages": [
                {"ecosystem": eco, "package": name, "version": "0.0.0"} for name in names]})

            def legal(assignment):
                for name, number in assignment.items():
                    for item in requirements[name, number]:
                        other = item["package"]
                        if number or assignment[other]:
                            if assignment[other] < int(item["range"]["introduced"].split(".")[0]):
                                return False
                return True

            for slots in range(4):
                plan = state.plan(0, slots)
                chosen = {row["package"]: int(row["version"].split(".")[0]) for row in plan}
                final = {name: chosen.get(name, 0) for name in names}
                self.assertTrue(legal(final), (trial, slots, plan))
                self.assertLessEqual(len(chosen), slots)
                if len(chosen) < slots:
                    for values in itertools.product(range(3), repeat=3):
                        candidate = dict(zip(names, values))
                        if any(candidate[name] != value for name, value in chosen.items()):
                            continue
                        if sum(bool(value) for value in values) > slots or not legal(candidate):
                            continue
                        self.assertFalse(any(name not in chosen and value == 2 for name, value in candidate.items()),
                                         (trial, slots, chosen, candidate))

    def release(self, name, text, requires=(), eco="wren"):
        return self.post("/releases", {"ecosystem": eco, "package": name, "version": text,
            "requires": list(requires), "day": 0})

    def requirement(self, name, start=None, end=None):
        return {"package": name, "range": {"introduced": start, "fixed": end}}

    def scan(self, values, day=0):
        return self.post("/deployments/d1/scans", {"day": day, "packages": [
            {"ecosystem": "wren", "package": name, "version": text} for name, text in values.items()]}, "scanner", 200)

    def advisory(self, aid="A", package="lib", day=0):
        self.post("/advisories", {"advisory_id": aid, "ecosystem": "wren", "package": package,
            "ranges": [{"introduced": None, "fixed": "1.1.0"}], "severity": 90, "likelihood": 0, "day": day})

    def test_simultaneous_bundle_incoming_requirements(self):
        self.release("lib", "1.0.0")
        self.release("lib", "1.1.0")
        self.release("lib", "2.0.0")
        for client in ("api", "worker"):
            self.release(client, "1.0.0", [self.requirement("lib", end="1.1.0")])
            self.release(client, "2.0.0", [self.requirement("lib", "1.1.0", "2.0.0" if client == "worker" else None)])
        self.advisory()
        self.scan({"lib": "1.0.0", "api": "1.0.0", "worker": "1.0.0"})
        self.assertEqual(self.call("GET", "/exposures")[1]["exposures"][0]["via"], ["api", "worker"])
        self.assertEqual(self.post("/plans", {"day": 0, "slots": 2}, "ops")["plan"]["upgrades"], [])
        plan = self.post("/plans", {"day": 1, "slots": 3}, "ops")["plan"]
        self.assertEqual({row["package"]: row["version"] for row in plan["upgrades"]},
                         {"lib": "1.1.0", "api": "2.0.0", "worker": "2.0.0"})
        self.assertEqual(self.call("GET", "/deployments/d1")[1]["deployment"]["packages"][1]["version"], "1.0.0")
        doc = self.call("GET", "/_test/export")[1]
        self.assertEqual(self.call("POST", "/_test/import", doc)[0], 204)

    def test_history_same_day_continuity_reopen_and_flags(self):
        for text in ("1.0.0", "1.0.1", "2.0.0"):
            self.release("lib", text)
        self.advisory()
        self.scan({"lib": "1.0.0"}, 1)
        self.scan({"lib": "1.0.1"}, 2)
        self.post("/advisories/A/exploited", {"day": 3}, status=200)
        self.post("/deployments/d1/changes", {"day": 3, "criticality": 5}, "ops", 200)
        self.scan({"lib": "2.0.0"}, 4)
        self.scan({"lib": "1.0.0"}, 4)
        self.post("/plans", {"day": 9, "slots": 0}, "ops")
        old = self.call("GET", "/exposures?as_of=2")[1]["exposures"][0]
        self.assertEqual((old["version"], old["opened_day"], old["fix_by"], old["exploited"]), ("1.0.1", 1, 8, False))
        new = self.call("GET", "/exposures?as_of=4")[1]["exposures"][0]
        self.assertEqual((new["opened_day"], new["fix_by"]), (4, 11))
        self.assertEqual(self.call("GET", "/summary?as_of=2")[1]["risk"], 270)
        self.assertEqual(self.call("GET", "/summary?as_of=3")[1]["risk"], 4500)
        self.assertEqual(self.call("GET", "/deployments/d1?as_of=0")[1]["deployment"]["last_scan_day"], None)
        self.assertEqual(self.call("GET", "/exposures?limit=0&as_of=no")[0], 422)
        doc = self.call("GET", "/_test/export")[1]
        self.assertEqual(self.call("POST", "/_test/import", doc)[0], 204)
        self.assertEqual(self.call("GET", "/exposures?as_of=2")[1]["exposures"][0], old)

    def test_cycles_and_missing_dependencies(self):
        self.release("lib", "1.0.0", [self.requirement("api")])
        self.release("api", "1.0.0", [self.requirement("lib")])
        self.release("lib", "2.0.0", [self.requirement("missing")])
        self.advisory()
        self.scan({"lib": "1.0.0", "api": "1.0.0"})
        self.assertEqual(self.call("GET", "/exposures")[1]["exposures"][0]["via"], [])
        self.assertEqual(self.post("/plans", {"day": 0, "slots": 100}, "ops")["plan"]["upgrades"], [])


if __name__ == "__main__":
    unittest.main()
