"""Focused D3 regressions: indexed eligibility and semantic import rollback."""
import copy
import unittest

from domain import export_document
import test_service as service_cases


class ReplayTests(unittest.TestCase):
    setUp = service_cases.ServiceTests.setUp
    tearDown = service_cases.ServiceTests.tearDown
    call = service_cases.ServiceTests.call
    post = service_cases.ServiceTests.post

    def seed(self):
        for eco, name in (("heron", "shared"), ("plain", "solo"), ("wren", "safe")):
            for text in ("1.0.0", "2.0.0"):
                self.post("/releases", {"ecosystem": eco, "package": name, "version": text, "day": 0})
            self.post("/advisories", {"advisory_id": name, "ecosystem": eco, "package": name,
                "ranges": [{"introduced": None, "fixed": "2.0.0"}], "severity": 0,
                "likelihood": 0, "day": 0})
        for did in ("d1", "d2"):
            self.post("/deployments/" + did + "/scans", {"day": 0, "packages": [
                {"ecosystem": eco, "package": name, "version": text} for eco, name, text in
                (("heron", "shared", "1.0.0"), ("plain", "solo", "1.0.0"),
                 ("wren", "safe", "2.0.0"))]}, "scanner", 200)

    def reference_eligible(self, day, excluded):
        state = self.store.state
        result = set()
        for did, active in state.exposures.items():
            dep = state.deployments[did]
            if day % 7 not in dep["windows"] or state.frozen(did, day):
                continue
            packages = {}
            for aid in active:
                advisory = state.advisories[aid]
                key = advisory["ecosystem"], advisory["package"]
                packages.setdefault(key, []).append(aid)
            for key, aids in packages.items():
                if (did, key) not in excluded:
                    result.add((did, key, tuple(sorted(aids))))
        return result

    def test_indexed_eligibility_matches_exposure_fold(self):
        self.seed()
        state = self.store.state
        pairs = [(did, key) for did in state.deployments for key in state.deployments[did]["packages"]]
        for excluded in (set(), set(pairs), {pairs[0]}, set(pairs[::2])):
            for day in (0, 1, 7):
                self.assertEqual(set(state.eligible(day, excluded)), self.reference_eligible(day, excluded))
        self.post("/freezes", {"deployment_id": "d1", "day": 0, "from": 1, "until": 7}, "team1")
        self.post("/deployments/d2/changes", {"day": 0, "windows": [1]}, "ops", 200)
        self.post("/deployments/d1/scans", {"day": 0, "packages": []}, "scanner", 200)
        for day in (0, 1, 7, 8):
            self.assertEqual(set(state.eligible(day, {pairs[0]})), self.reference_eligible(day, {pairs[0]}))

    def test_resigned_plan_corruption_rejected_atomically(self):
        self.seed()
        self.post("/plans", {"day": 0, "slots": 10}, "ops")
        original = self.call("GET", "/_test/export")[1]
        record_index = next(i for i, row in enumerate(original["payload"]["records"]) if row["path"] == "/plans")

        def omit_plain(plan):
            plan["upgrades"] = [row for row in plan["upgrades"] if row["ecosystem"] != "plain"]

        def duplicate_pair(plan):
            plan["upgrades"].append(copy.deepcopy(plan["upgrades"][0]))

        def change_target(plan):
            plan["upgrades"][0]["version"] = "1.0.0"

        for mutate in (omit_plain, duplicate_pair, change_target):
            with self.subTest(mutation=mutate.__name__):
                payload = copy.deepcopy(original["payload"])
                mutate(payload["records"][record_index]["response"]["plan"])
                damaged = export_document(payload["initial"], payload["records"], payload["legacy"])
                self.assertEqual(self.call("POST", "/_test/import", damaged)[0], 422)
                self.assertEqual(self.call("GET", "/_test/export")[1], original)
        self.assertEqual(self.call("POST", "/_test/import", original)[0], 204)
        self.assertEqual(self.call("GET", "/_test/export")[1], original)


if __name__ == "__main__":
    unittest.main()
