"""Early representative upper-bound development fixture, no containers."""
import time
from domain import State


def main():
    state = State({"teams": [{"team_id": "t", "token": "t"}], "deployments": [
        {"deployment_id": "d%03d" % i, "team_id": "t", "criticality": 5, "windows": list(range(7))}
        for i in range(300)], "feed_token": "f", "scanner_token": "s", "ops_token": "o"})
    ecosystems = ("plain", "wren", "heron", "crane")
    for eco in ecosystems:
        for number in range(750):
            state.apply("releases", None, {"ecosystem": eco, "package": "lib", "version": "%d.0.0" % number, "day": 0})
        for number in range(150):
            state.apply("advisories", None, {"advisory_id": eco + str(number), "ecosystem": eco,
                "package": "lib", "ranges": [{"introduced": None, "fixed": "749.0.0"}],
                "severity": 80, "likelihood": 500, "day": 0})
    for did in state.deployments:
        state.apply("scans", did, {"day": 0, "packages": [
            {"ecosystem": eco, "package": "lib", "version": "0.0.0"} for eco in ecosystems]})
    started = time.perf_counter()
    upgrades = state.plan(0, 12)
    plan_seconds = time.perf_counter() - started
    groups = {(row["ecosystem"], row["package"], row["version"],
               row["deployment_id"] if row["ecosystem"] == "plain" else "") for row in upgrades}
    assert len(groups) == 12 and len(upgrades) == 909
    started = time.perf_counter()
    summary = state.read("summary", None, "role:ops", {})
    summary_seconds = time.perf_counter() - started
    assert summary["open_exposures"] == 180000
    print({"releases": 3000, "advisories": 600, "deployments": 300, "open_exposures": 180000,
           "plan_slots": len(groups), "upgrades": len(upgrades), "plan_seconds": plan_seconds,
           "cold_summary_seconds": summary_seconds}, flush=True)
    assert plan_seconds < 1 and summary_seconds < 1


if __name__ == "__main__":
    main()
