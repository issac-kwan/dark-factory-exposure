"""Reproducible stated-volume planner check; no official tests or containers."""
import time
import sys
from domain import State, canonical, export_document, import_document


def run(concentrated=False):
    state = State({"teams": [{"team_id": "t", "token": "t"}],
                   "deployments": [{"deployment_id": "d%03d" % i, "team_id": "t", "criticality": 5,
                                    "windows": list(range(7))} for i in range(300)],
                   "feed_token": "f", "scanner_token": "s", "ops_token": "o"})
    for package in range(100):
        for release in range(30):
            state.apply("releases", None, {"package": "p%03d" % package,
                        "version": "1.%d.0" % release, "day": 0})
    for advisory in range(600):
        state.apply("advisories", None, {"advisory_id": "a%03d" % advisory,
                    "package": "p%03d" % (advisory % (30 if concentrated else 100)),
                    "ranges": [{"introduced": None, "fixed": "1.%d.0" % (advisory % 29 + 1)}],
                    "severity": 80, "likelihood": 500, "day": 0})
    for deployment in range(300):
        state.apply("scans", "d%03d" % deployment, {"day": 0, "packages": [
            {"package": "p%03d" % package, "version": "1.0.0"} for package in range(30)]})
    durations = []
    for day in (0, 1):
        started = time.perf_counter()
        upgrades = state.plan(day, 1000)
        durations.append(time.perf_counter() - started)
        assert len(upgrades) == 1000
    print({"concentrated": concentrated, "deployments": 300, "releases": 3000,
           "advisories": 600, "open_exposures": sum(map(len, state.exposures.values())),
           "plan_seconds_cold_warm": durations, "upgrades": len(upgrades)}, flush=True)


def transfer():
    initial = {"teams": [{"team_id": "t", "token": "t"}],
               "deployments": [{"deployment_id": "d%03d" % i, "team_id": "t", "criticality": 5,
                                "windows": list(range(7))} for i in range(300)],
               "feed_token": "f", "scanner_token": "s", "ops_token": "o"}
    state, records = State(initial), []

    def write(caller, path, body, plan=None):
        _, _, record = state.write(caller, path, "k%d" % len(records), canonical(body).encode(), plan)
        assert record["status"] in (200, 201)
        records.append(record)

    for package in range(100):
        for release in range(30):
            write("role:feed", "/releases", {"package": "p%03d" % package,
                  "version": "1.%d.0" % release, "day": 0})
    for advisory in range(600):
        write("role:feed", "/advisories", {"advisory_id": "a%03d" % advisory,
              "package": "p%03d" % (advisory % 30), "ranges": [{"introduced": None, "fixed": "1.29.0"}],
              "severity": 80, "likelihood": 500, "day": 0})
    for deployment in range(300):
        write("role:scanner", "/deployments/d%03d/scans" % deployment, {"day": 0,
              "packages": [{"package": "p%03d" % package, "version": "1.0.0"} for package in range(30)]})
    upgrades = state.plan(0, 1000)
    # Homogeneous weights and unchanged scans make these exact same selections
    # optimal on each fixture day; validate them instead of spending time scoring
    # them again while constructing a replay-performance fixture.
    for day in range(180):
        write("role:ops", "/plans", {"day": day, "slots": 1000},
              {"day": day, "slots": 1000, "upgrades": upgrades})
    started = time.perf_counter()
    document = export_document(initial, records)
    export_seconds = time.perf_counter() - started
    started = time.perf_counter()
    restored = import_document(document)
    import_seconds = time.perf_counter() - started
    assert len(restored.plans) == 180 and restored.day == 179
    print({"synthetic_transfer_records": len(records), "plans": 180, "planned_upgrades": 180000,
           "open_exposures": sum(map(len, restored.exposures.values())),
           "export_bytes": len(canonical(document)), "export_seconds": export_seconds,
           "replay_validation_seconds": import_seconds}, flush=True)


if __name__ == "__main__":
    if "--transfer" in sys.argv:
        transfer()
    else:
        run()
        run(True)
