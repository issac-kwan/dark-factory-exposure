"""Preserved Stage 1 oracle validates the isolated legacy replay engine."""
import random
import unittest

from legacy_domain import State


def numeric(text):
    return tuple(map(int, text.split(".")))


def affected(advisory, text):
    value = numeric(text)
    return any((r["introduced"] is None or numeric(r["introduced"]) <= value) and
               (r["fixed"] is None or value < numeric(r["fixed"])) for r in advisory["ranges"])


def brute_force(state, day, slots):
    candidates = []
    for did, dep in state.deployments.items():
        if day % 7 not in dep["windows"]:
            continue
        for package, current in dep["packages"].items():
            best = None
            for text in state.releases.get(package, {}):
                if numeric(text) <= numeric(current):
                    continue
                closed_weight = introduced_weight = closed_count = 0
                for aid, advisory in state.advisories.items():
                    if advisory["package"] != package:
                        continue
                    was = affected(advisory, current)
                    after = affected(advisory, text)
                    base = dep["criticality"] * advisory["severity"] * (
                        10 if advisory["exploited_day"] is not None and advisory["exploited_day"] <= day else 1)
                    if was and not after:
                        closed_count += 1
                        closed_weight += base * (5 if day > state.exposures[did][aid][1] else 1)
                    elif after and not was:
                        introduced_weight += base
                if closed_count:
                    score = closed_weight - introduced_weight, closed_weight, closed_count, numeric(text)
                    if best is None or score > best:
                        best = score
            if best is not None:
                candidates.append((best, did, package))
    candidates.sort(key=lambda entry: (-entry[0][0], -entry[0][1], -entry[0][2], entry[1], entry[2]))
    return [{"deployment_id": did, "package": package, "version": ".".join(map(str, score[3]))}
            for score, did, package in candidates[:slots]]


class PlannerOracleTests(unittest.TestCase):
    def test_zero_and_negative_benefit_still_fill_available_slot(self):
        for severity in (0, 100):
            state = State({"teams": [{"team_id": "t", "token": "t"}], "deployments": [
                {"deployment_id": "d", "team_id": "t", "criticality": 1, "windows": [0]}],
                "feed_token": "f", "scanner_token": "s", "ops_token": "o"})
            for text in ("1.0.0", "2.0.0"):
                state.apply("releases", None, {"package": "p", "version": text, "day": 0})
            state.apply("advisories", None, {"advisory_id": "old", "package": "p", "severity": 0,
                "likelihood": 0, "ranges": [{"introduced": None, "fixed": "2.0.0"}], "day": 0})
            state.apply("advisories", None, {"advisory_id": "new", "package": "p", "severity": severity,
                "likelihood": 0, "ranges": [{"introduced": "2.0.0", "fixed": None}], "day": 0})
            state.apply("scans", "d", {"day": 0, "packages": [{"package": "p", "version": "1.0.0"}]})
            self.assertEqual(state.plan(0, 0), [])
            self.assertEqual(state.plan(0, 10), [{"deployment_id": "d", "package": "p", "version": "2.0.0"}])
            self.assertEqual(state.plan(0, 10), brute_force(state, 0, 10))

    def test_randomized_interval_sweep_matches_exhaustive_oracle(self):
        randomizer = random.Random(20261216)
        comparisons = 0
        for fixture in range(60):
            state = State({"teams": [{"team_id": "t", "token": "t"}], "deployments": [
                {"deployment_id": "d%d" % i, "team_id": "t", "criticality": randomizer.randint(1, 5),
                 "windows": randomizer.sample(range(7), randomizer.randint(1, 7))} for i in range(5)],
                "feed_token": "f", "scanner_token": "s", "ops_token": "o"})
            texts = ["1.%d.0" % v for v in (0, 1, 2, 3, 9, 10, 11, 19, 20, 999999999)]
            for package in ("p", "q", "r"):
                for text in texts:
                    state.apply("releases", None, {"package": package, "version": text, "day": 0})
            for number in range(24):
                ranges = []
                for _ in range(randomizer.randint(1, 4)):
                    left, right = sorted(randomizer.sample(range(12), 2))
                    ranges.append({"introduced": None if left == 0 else texts[min(left - 1, 9)],
                                   "fixed": None if right == 11 else texts[right - 1]})
                state.apply("advisories", None, {"advisory_id": "a%d" % number,
                    "package": randomizer.choice(("p", "q", "r")), "ranges": ranges,
                    "severity": randomizer.choice((0, 39, 40, 69, 70, 89, 90, 100)),
                    "likelihood": randomizer.randint(0, 1000), "day": 1})
            for index, did in enumerate(state.deployments):
                state.apply("scans", did, {"day": index + 2, "packages": [
                    {"package": package, "version": randomizer.choice(texts)} for package in ("p", "q", "r")]})
            # Warm the structural cache, then alter both versions and advisories.
            state.plan(10, 1000)
            state.apply("releases", None, {"package": "p", "version": "2.0.0", "day": 10})
            state.apply("advisories", None, {"advisory_id": "late", "package": "p", "ranges": [
                {"introduced": "1.10.0", "fixed": "2.0.0"}], "severity": 100, "likelihood": 0, "day": 10})
            for aid in randomizer.sample(list(state.advisories), 8):
                state.apply("exploited", aid, {"day": 11})
            for day in (12, 33, 101, 200):
                slots = randomizer.choice((0, 1, 3, 10, 1000))
                self.assertEqual(state.plan(day, slots), brute_force(state, day, slots), (fixture, day, slots))
                comparisons += 1
        self.assertEqual(comparisons, 240)


if __name__ == "__main__":
    unittest.main()
