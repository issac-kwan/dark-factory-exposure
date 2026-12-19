import base64
import copy
import json
from pathlib import Path
import random
import unittest

from domain import canonical, contains, export_document, version
import test_service as service_cases


class Stage2Tests(unittest.TestCase):
    setUp = service_cases.ServiceTests.setUp
    tearDown = service_cases.ServiceTests.tearDown
    call = service_cases.ServiceTests.call
    post = service_cases.ServiceTests.post
    exposures = service_cases.ServiceTests.exposures
    def test_ecosystem_identity_equivalent_spelling_and_text(self):
        pairs = {"plain": ("1.0.0", "1.0.0"), "wren": ("1.0.0+build", "1.0.0+other"),
                 "heron": ("1.0", "0!1.0.0"), "crane": ("1.02", "0:01.2-00")}
        packages = []
        for eco, (released, scanned) in pairs.items():
            self.post("/releases", {"ecosystem": eco, "package": "lib", "version": released, "day": 0})
            self.post("/releases", {"ecosystem": eco, "package": "lib", "version": scanned, "day": 0}, status=409)
            self.post("/advisories", {"advisory_id": eco, "ecosystem": eco, "package": "lib", "ranges": [
                {"introduced": None, "fixed": None}], "severity": 90, "likelihood": 0, "day": 0})
            packages.append({"ecosystem": eco, "package": "lib", "version": scanned})
        response = self.post("/deployments/d1/scans", {"day": 0, "packages": packages}, "scanner", 200)
        self.assertEqual(response["deployment"]["packages"], sorted(packages, key=lambda row: row["ecosystem"]))
        self.assertEqual(len(self.exposures()), 4)
        for eco in pairs:
            found = self.call("GET", "/exposures?ecosystem=" + eco)[1]["exposures"]
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]["version"], pairs[eco][1])
        self.assertEqual(self.call("GET", "/exposures?ecosystem=invalid")[0], 422)

    def test_shared_slots_yank_and_freeze_boundaries(self):
        for eco in ("plain", "heron"):
            for text in ("1.0.0", "2.0.0", "3.0.0"):
                self.post("/releases", {"ecosystem": eco, "package": "lib", "version": text, "day": 0})
            self.post("/advisories", {"advisory_id": eco, "ecosystem": eco, "package": "lib", "ranges": [
                {"introduced": None, "fixed": "2.0.0"}], "severity": 90, "likelihood": 0, "day": 0})
        for did in ("d1", "d2"):
            self.post("/deployments/" + did + "/scans", {"day": 0, "packages": [
                {"ecosystem": eco, "package": "lib", "version": "1.0.0"} for eco in ("plain", "heron")]}, "scanner", 200)
        first = self.post("/plans", {"day": 0, "slots": 1}, "ops")["plan"]["upgrades"]
        self.assertEqual(len(first), 2)
        self.assertTrue(all(row["ecosystem"] == "heron" for row in first))
        yank = self.post("/yanks", {"ecosystem": "heron", "package": "lib", "version": "3", "day": 0}, status=200)
        self.assertEqual(yank["yank"]["version"], "3.0.0")
        self.post("/yanks", {"ecosystem": "heron", "package": "lib", "version": "3.0", "day": 0}, status=409)
        self.post("/freezes", {"deployment_id": "d2", "from": 0, "until": 7, "day": 0}, "team1", 404)
        self.post("/freezes", {"deployment_id": "d1", "from": 1, "until": 7, "day": 0}, "team1")
        self.assertEqual(self.post("/plans", {"day": 7, "slots": 1000}, "ops")["plan"]["upgrades"], [
            {"deployment_id": "d2", "ecosystem": "heron", "package": "lib", "version": "2.0.0"},
            {"deployment_id": "d2", "ecosystem": "plain", "package": "lib", "version": "3.0.0"}])
        self.post("/deployments/d1/scans", {"day": 8, "packages": [
            {"ecosystem": "heron", "package": "lib", "version": "3.0"}]}, "scanner", 200)
        self.assertEqual(self.call("GET", "/deployments/d1")[1]["deployment"]["packages"][0]["version"], "3.0")
        exported = self.call("GET", "/_test/export")[1]
        self.assertEqual(self.call("POST", "/_test/import", exported)[0], 204)

    def test_actual_stage1_export_keeps_original_completed_responses(self):
        path = Path(__file__).parent / "dev-evidence" / "stage1-export.json"
        if not path.exists():
            path = Path("/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/reviewer-6982ebe-20261216-1633/default/export.json")
        document = json.loads(path.read_text())
        self.assertEqual(self.call("POST", "/_test/import", document)[0], 204)
        self.assertEqual(self.store.state.day, max([0] + [json.loads(base64.b64decode(row["raw"]))["day"]
                         for row in document["payload"]["records"] if row["status"] in (200, 201)]))
        records = document["payload"]["records"]
        checked = 0
        for record in records[:10] + records[-10:]:
            caller = record["caller"]
            auth = "Bearer " + self.store.state.callers[caller]
            result = self.store.request("POST", record["path"], auth, record["key"], base64.b64decode(record["raw"]))
            self.assertEqual(result, (record["status"], record["response"]))
            checked += 1
        self.assertGreater(checked, 0)
        continued = {"ecosystem": "wren", "package": "new-package", "version": "1.0.0-rc.1+original", "day": self.store.state.day}
        token = self.store.state.callers["role:feed"]
        result = self.post("/releases", continued, token, 201, "after-migration")
        exported = self.call("GET", "/_test/export")[1]
        self.assertEqual(self.call("POST", "/_test/import", exported)[0], 204)
        self.store.db.close()
        from service import Store
        self.store = Store(self.filename)
        self.assertEqual(self.call("POST", "/releases", continued, token, "after-migration"), (201, result))

    def test_randomized_shared_plan_legality_and_no_underfill(self):
        generator = random.Random(202617)
        for index in range(16):
            from test_service import RESET
            self.call("POST", "/_test/reset", RESET)
            for eco in ("plain", "wren", "heron", "crane"):
                for number in range(5):
                    self.post("/releases", {"ecosystem": eco, "package": "lib", "version": "%d.0.0" % number, "day": 0})
                self.post("/advisories", {"advisory_id": eco, "ecosystem": eco, "package": "lib", "ranges": [
                    {"introduced": None, "fixed": "%d.0.0" % generator.randint(2, 4)}],
                    "severity": generator.choice((0, 40, 90)), "likelihood": 0, "day": 0})
                if generator.choice((False, True)):
                    self.post("/yanks", {"ecosystem": eco, "package": "lib", "version": "4.0.0", "day": 0}, status=200)
            for did in ("d1", "d2"):
                self.post("/deployments/" + did + "/scans", {"day": 0, "packages": [
                    {"ecosystem": eco, "package": "lib", "version": "%d.0.0" % generator.randint(0, 3)}
                    for eco in ("plain", "wren", "heron", "crane")]}, "scanner", 200)
            slots = generator.randrange(6)
            plan = self.post("/plans", {"day": 0, "slots": slots}, "ops")["plan"]
            chosen, groups = set(), set()
            for row in plan["upgrades"]:
                pair = row["deployment_id"], (row["ecosystem"], row["package"])
                self.assertNotIn(pair, chosen)
                chosen.add(pair)
                target = version(row["ecosystem"], row["version"])
                self.assertNotIn((pair[1], target), self.store.state.yanked)
                self.assertGreater(target, version(row["ecosystem"], self.store.state.deployments[pair[0]]["packages"][pair[1]]))
                groups.add((pair[1], target, pair[0] if row["ecosystem"] == "plain" else ""))
            self.assertLessEqual(len(groups), slots)
            if len(groups) < slots:
                for did, key, aids in self.store.state.eligible(0):
                    if (did, key) in chosen:
                        continue
                    current = version(key[0], self.store.state.deployments[did]["packages"][key])
                    self.assertFalse(any(candidate > current and any(not contains(self.store.state.advisories[aid], candidate)
                        for aid in aids) for candidate in self.store.state.release_order[key]))
