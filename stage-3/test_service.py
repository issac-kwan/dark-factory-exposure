"""Development checks derived from the complete Stage 1 contract."""

import concurrent.futures
import copy
import json
import os
import random
import tempfile
import time
import unittest

from domain import canonical, export_document
from service import Store


RESET = {"teams": [{"team_id": "t1", "token": "team1"}, {"team_id": "t2", "token": "team2"}],
         "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": list(range(7))},
                         {"deployment_id": "d2", "team_id": "t2", "criticality": 5, "windows": [0]}],
         "feed_token": "feed", "scanner_token": "scanner", "ops_token": "ops"}


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.filename = os.path.join(self.directory.name, "state.sqlite3")
        self.store = Store(self.filename)
        self.number = 0
        self.assertEqual(self.call("POST", "/_test/reset", RESET)[0], 204)

    def tearDown(self):
        self.store.db.close()
        self.directory.cleanup()

    def call(self, method, path, body=None, token="ops", key=None, store=None):
        self.number += 1
        raw = canonical(body).encode() if body is not None else b""
        return (store or self.store).request(method, path, "Bearer " + token,
                                             key or "key-" + str(self.number), raw)

    def post(self, path, body, token="feed", status=201, key=None):
        result = self.call("POST", path, body, token, key)
        self.assertEqual(result[0], status, result)
        return result[1]

    def release(self, text, package="lib", day=0):
        return self.post("/releases", {"package": package, "version": text, "day": day})

    def advisory(self, aid="A1", introduced=None, fixed="2.0.0", severity=90, day=0):
        return self.post("/advisories", {"advisory_id": aid, "package": "lib", "day": day,
                                      "ranges": [{"introduced": introduced, "fixed": fixed}],
                                      "severity": severity, "likelihood": 500})

    def scan(self, text, day=0, did="d1"):
        return self.post("/deployments/" + did + "/scans", {"day": day, "packages": [] if text is None else [
            {"package": "lib", "version": text}]}, "scanner", 200)

    def exposures(self):
        return self.call("GET", "/exposures")[1]["exposures"]

    def test_exposure_lifecycle_deadlines_and_exact_risk(self):
        for text in ("1.0.0", "1.10.0", "2.0.0"):
            self.release(text)
        self.scan("1.0.0")
        self.advisory(day=3)
        self.assertEqual((self.exposures()[0]["opened_day"], self.exposures()[0]["fix_by"]), (3, 10))
        self.scan("1.10.0", 4)
        self.post("/deployments/d1/changes", {"day": 10, "criticality": 5}, "ops", 200)
        self.assertFalse(self.exposures()[0]["overdue"])
        self.post("/advisories/A1/exploited", {"day": 11}, status=200)
        self.assertEqual(self.call("GET", "/summary")[1], {"day": 11, "open_exposures": 1,
                         "overdue": 1, "exploited_open": 1, "risk": 22500})
        self.assertEqual(self.exposures()[0]["version"], "1.10.0")
        self.scan("2.0.0", 12)
        self.assertEqual(self.exposures(), [])
        self.scan("1.0.0", 13)
        self.assertEqual(self.exposures()[0]["fix_by"], 20)

    def test_retry_refusal_rotation_and_restart(self):
        body = {"day": 2, "packages": [{"package": "lib", "version": "1.0.0"}]}
        first = self.call("POST", "/deployments/d1/scans", body, "scanner", "refused")
        self.assertEqual(first[1]["error"]["code"], "unknown_release")
        self.release("1.0.0", day=3)
        self.assertEqual(self.call("POST", "/deployments/d1/scans", body, "scanner", "refused"), first)
        self.post("/tokens", {"role": "scanner", "token": "new-scanner", "day": 3}, "ops", 200)
        self.assertEqual(self.call("POST", "/deployments/d1/scans", body, "scanner", "refused")[0], 401)
        self.assertEqual(self.call("POST", "/deployments/d1/scans", body, "new-scanner", "refused"), first)
        self.store.db.close()
        self.store = Store(self.filename)
        self.assertEqual(self.call("POST", "/deployments/d1/scans", body, "new-scanner", "refused"), first)
        self.post("/tokens", {"role": "scanner", "token": "scanner", "day": 3}, "ops", 409)
        reused = self.call("POST", "/deployments/d2/scans", body, "new-scanner", "refused")
        self.assertEqual(reused[1]["error"]["code"], "idempotency_key_reuse")

    def test_validation_precedence_and_access_control(self):
        malformed = b'{"day":'
        cases = [("unknown", "/deployments/missing/scans", 401),
                 ("feed", "/deployments/missing/scans", 403),
                 ("scanner", "/deployments/missing/scans", 404),
                 ("scanner", "/deployments/d1/scans", 422)]
        for bearer, path, expected in cases:
            self.assertEqual(self.store.request("POST", path, "Bearer " + bearer, "x", malformed)[0], expected)
        self.assertEqual(self.call("GET", "/deployments/d2", token="team1")[0], 404)
        self.assertEqual(self.call("GET", "/summary", token="team1")[0], 403)
        for text in ("01.0.0", "1.0", "1.0.0-alpha", "1000000000.0.0", "1.0.0\n", "١.0.0"):
            self.post("/releases", {"package": "lib", "version": text, "day": 0}, status=422)
        self.release("999999999.999999999.999999999")
        for body in ({"day": True, "slots": 1}, {"day": 0, "slots": 1.0}, {"day": 0, "slots": 1, "extra": 0}):
            self.post("/plans", body, "ops", 422)
        self.post("/advisories", {"advisory_id": "A", "package": "lib", "ranges": [
            {"introduced": None, "fixed": None, "extra": 1}], "severity": 0, "likelihood": 0, "day": 0}, status=422)
        self.assertEqual(self.store.request("POST", "/plans", "Bearer ops", "dup", b'{"day":0,"day":1,"slots":0}')[0], 422)

    def test_unknown_path_id_refusal_is_still_a_completed_response(self):
        first = self.call("POST", "/advisories/A1/exploited", {"day": 0}, "feed", "missing")
        self.assertEqual(first[0], 404)
        self.advisory()
        self.assertEqual(self.call("POST", "/advisories/A1/exploited", {"day": 0}, "feed", "missing"), first)
        exported = self.call("GET", "/_test/export")[1]
        self.assertEqual(self.call("POST", "/_test/import", exported)[0], 204)
        self.assertEqual(self.call("POST", "/advisories/A1/exploited", {"day": 0}, "feed", "missing"), first)

    def test_transfer_is_atomic_and_preserves_responses(self):
        self.release("1.0.0")
        self.advisory()
        self.scan("1.0.0", 1)
        self.post("/plans", {"day": 2, "slots": 1}, "ops", 201, "plan")
        document = self.call("GET", "/_test/export")[1]
        old_summary = self.call("GET", "/summary")
        changed = copy.deepcopy(document)
        changed["payload"]["records"][0]["response"]["release"]["version"] = "9.0.0"
        self.assertEqual(self.call("POST", "/_test/import", changed)[0], 422)
        # Even a recomputed checksum cannot make an inconsistent journal valid.
        changed = export_document(changed["payload"]["initial"], changed["payload"]["records"])
        self.assertEqual(self.call("POST", "/_test/import", changed)[0], 422)
        self.assertEqual(self.call("GET", "/summary"), old_summary)
        self.call("POST", "/_test/reset", RESET)
        self.assertEqual(self.call("POST", "/_test/import", document)[0], 204)
        self.assertEqual(self.call("GET", "/summary"), old_summary)
        self.assertEqual(self.call("GET", "/_test/export")[1], document)
        self.assertEqual(self.call("POST", "/plans", {"day": 2, "slots": 1}, "ops", "plan")[0], 201)
        for body in ({}, {"payload": {}}, [], None):
            self.assertEqual(self.call("POST", "/_test/import", body)[0], 422)

    def test_import_rejects_fabricated_plan_and_underfill(self):
        self.release("1.0.0")
        self.release("2.0.0")
        self.advisory()
        self.scan("1.0.0")
        self.post("/plans", {"day": 0, "slots": 2}, "ops", 201)
        document = self.call("GET", "/_test/export")[1]
        for upgrades in ([], [{"deployment_id": "d1", "package": "lib", "version": "1.0.0"}],
                         [{"deployment_id": "d1", "package": "lib", "version": "2.0.0"}] * 2):
            changed = copy.deepcopy(document["payload"]["records"])
            changed[-1]["response"]["plan"]["upgrades"] = upgrades
            changed = export_document(document["payload"]["initial"], changed)
            self.assertEqual(self.call("POST", "/_test/import", changed)[0], 422)

    def test_plan_invariants_and_no_scan_mutation(self):
        for text in ("1.0.0", "1.9.0", "1.10.0", "2.0.0", "3.0.0"):
            self.release(text)
        self.advisory("A1", fixed="1.10.0")
        self.advisory("A2", fixed="2.0.0")
        self.advisory("A3", introduced="3.0.0", fixed=None, severity=100)
        self.scan("1.0.0")
        self.scan("1.0.0", did="d2")
        before = self.call("GET", "/deployments/d1")
        plan = self.post("/plans", {"day": 1, "slots": 1000}, "ops")["plan"]
        self.assertEqual(plan["upgrades"], [{"deployment_id": "d1", "ecosystem": "plain", "package": "lib", "version": "2.0.0"}])
        self.assertEqual(self.call("GET", "/deployments/d1"), before)
        self.assertEqual(len(self.exposures()), 4)
        self.post("/plans", {"day": 1, "slots": 1}, "ops", 409)
        zero = self.post("/plans", {"day": 7, "slots": 0}, "ops")["plan"]
        self.assertEqual(zero["upgrades"], [])

    def test_concurrent_duplicate_and_distinct_writes(self):
        body = {"package": "lib", "version": "1.0.0", "day": 0}
        raw = canonical(body).encode()
        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as pool:
            results = list(pool.map(lambda _: self.store.request("POST", "/releases", "Bearer feed", "same", raw), range(50)))
        self.assertTrue(all(result == results[0] for result in results))
        self.assertEqual(results[0][0], 201)
        self.assertEqual(len(self.store.records), 1)
        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as pool:
            results = list(pool.map(lambda i: self.store.request("POST", "/releases", "Bearer feed", str(i), raw), range(50)))
        self.assertTrue(all(result[1]["error"]["code"] == "already_released" for result in results))
        self.assertEqual(len(self.store.records), 51)

    def test_large_integer_day_and_pagination(self):
        self.release("1.0.0")
        self.scan("1.0.0")
        self.advisory("a")
        self.advisory("Z")
        page = self.call("GET", "/exposures?limit=1")[1]
        self.assertEqual(page["exposures"][0]["advisory_id"], "Z")
        self.assertTrue(page["has_more"])
        page = self.call("GET", "/exposures?limit=1&after=d1/Z")[1]
        self.assertEqual(page["exposures"][0]["advisory_id"], "a")
        self.assertFalse(page["has_more"])
        huge = 10 ** 60 + 2
        self.post("/deployments/d1/changes", {"day": huge, "criticality": 4}, "ops", 200)
        self.assertEqual(self.call("GET", "/summary")[1]["day"], huge)
        self.assertTrue(all(exposure["overdue"] for exposure in self.exposures()))

    def test_summary_cache_invalidates_on_same_day_and_day_advancement(self):
        self.release("1.0.0")
        self.release("2.0.0")
        self.advisory()
        self.assertEqual(self.call("GET", "/summary")[1]["risk"], 0)
        self.scan("1.0.0")
        self.assertEqual(self.call("GET", "/summary")[1]["risk"], 270)
        self.post("/deployments/d1/changes", {"day": 0, "criticality": 5}, "ops", 200)
        self.assertEqual(self.call("GET", "/summary")[1]["risk"], 450)
        self.post("/advisories/A1/exploited", {"day": 0}, status=200)
        self.assertEqual(self.call("GET", "/summary")[1]["risk"], 4500)
        self.post("/plans", {"day": 8, "slots": 0}, "ops")
        self.assertEqual(self.call("GET", "/summary")[1]["risk"], 22500)
        self.scan("2.0.0", 8)
        self.assertEqual(self.call("GET", "/summary")[1]["risk"], 0)
        self.scan("1.0.0", 8)
        self.assertEqual(self.call("GET", "/summary")[1]["risk"], 4500)
        self.advisory("A2", fixed="2.0.0", severity=0, day=8)
        self.assertEqual(self.call("GET", "/summary")[1]["open_exposures"], 2)
        document = self.call("GET", "/_test/export")[1]
        self.call("POST", "/_test/reset", RESET)
        self.assertEqual(self.call("GET", "/summary")[1]["open_exposures"], 0)
        self.assertEqual(self.call("POST", "/_test/import", document)[0], 204)
        self.assertEqual(self.call("GET", "/summary")[1]["risk"], 4500)


if __name__ == "__main__":
    unittest.main()
