"""Reproducible stated-volume planner check; no official tests or containers."""
import time
import sys
import concurrent.futures
import threading
import random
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


def single_package(distinct=False, varied_ranges=False, fragmented=False):
    """D2 regression: permitted concentration, cold plans and 50 cold readers."""
    state = State({"teams": [{"team_id": "t", "token": "t"}],
                   "deployments": [{"deployment_id": "d%03d" % i, "team_id": "t", "criticality": 5,
                                    "windows": list(range(7))} for i in range(300)],
                   "feed_token": "f", "scanner_token": "s", "ops_token": "o"})
    for release in range(3000):
        state.apply("releases", None, {"package": "lib", "version": "%d.0.0" % release, "day": 0})
    for advisory in range(600):
        fixed = advisory * 4 + 500 if varied_ranges else 2999
        ranges = [{"introduced": None, "fixed": "%d.0.0" % fixed}]
        if fragmented:
            ranges = [{"introduced": "%d.0.0" % (segment * 300 + (advisory * 17 + segment * 31) % 150),
                       "fixed": "%d.0.0" % (segment * 300 + (advisory * 17 + segment * 31) % 150 + 150)}
                      for segment in range(10)]
        state.apply("advisories", None, {"advisory_id": "a%03d" % advisory, "package": "lib",
                    "ranges": ranges,
                    "severity": 80, "likelihood": 500, "day": 0})
    for deployment in range(300):
        # Varied mode also creates distinct active-exposure groups, rather than
        # merely different installed versions sharing the same exposure set.
        current = deployment * (9 if varied_ranges else 1) if distinct else 0
        state.apply("scans", "d%03d" % deployment, {"day": 0, "packages": [
            {"package": "lib", "version": "%d.0.0" % current}]})
    started = time.perf_counter()
    upgrades = state.plan(0, 1000)
    plan_seconds = time.perf_counter() - started
    eligible = sum(bool(active) for active in state.exposures.values())
    assert len(upgrades) == eligible
    lock, barrier = threading.RLock(), threading.Barrier(50)

    def read(_):
        barrier.wait(timeout=5)
        start = time.perf_counter()
        with lock:
            result = state.read("summary", None, "role:ops", {})
        return time.perf_counter() - start, result

    started = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=50) as pool:
        readings = list(pool.map(read, range(50)))
    wall_seconds = time.perf_counter() - started
    assert all(result == readings[0][1] for _, result in readings)
    maximum = max(duration for duration, _ in readings)
    print({"single_package": True, "distinct_installed_versions": distinct,
           "varied_ranges_and_exposure_groups": varied_ranges,
           "ten_fragmented_ranges_per_advisory": fragmented,
           "open_exposures": sum(map(len, state.exposures.values())), "plan_seconds": plan_seconds,
           "upgrades": len(upgrades), "summary_clients": 50,
           "summary_wall_seconds": wall_seconds, "summary_max_seconds": maximum}, flush=True)
    assert plan_seconds < 1 and maximum < 1, "ordinary request budget exceeded on development host"


def incomparable():
    """All 3,000 release advisory sets differ but have the same cardinality."""
    generator, ids, masks = random.Random(5), list(range(600)), []
    for _ in range(5):
        generator.shuffle(ids)
        active = set(ids[:300])
        for step in range(600):
            masks.append(active.copy())
            active.remove(ids[step])
            active.add(ids[(step + 300) % 600])
    state = State({"teams": [{"team_id": "t", "token": "t"}], "deployments": [
        {"deployment_id": "d%d" % i, "team_id": "t", "criticality": 5, "windows": list(range(7))}
        for i in range(300)], "feed_token": "f", "scanner_token": "s", "ops_token": "o"})
    for release in range(3000):
        state.apply("releases", None, {"package": "lib", "version": "%d.0.0" % release, "day": 0})
    maximum = 0
    for advisory in range(600):
        spans, start = [], None
        for release in range(3001):
            hit = release < 3000 and advisory in masks[release]
            if hit and start is None:
                start = release
            elif not hit and start is not None:
                spans.append({"introduced": "%d.0.0" % start,
                              "fixed": None if release == 3000 else "%d.0.0" % release})
                start = None
        maximum = max(maximum, len(spans))
        assert len(spans) <= 10
        state.apply("advisories", None, {"advisory_id": "a%d" % advisory, "package": "lib",
            "ranges": spans, "severity": 80, "likelihood": 500, "day": 0})
    for deployment in range(300):
        state.apply("scans", "d%d" % deployment, {"day": 0, "packages": [
            {"package": "lib", "version": "%d.0.0" % (deployment * 9)}]})
    started = time.perf_counter()
    upgrades = state.plan(0, 1000)
    duration = time.perf_counter() - started
    print({"incomparable_target_sets": True, "max_ranges": maximum, "plan_seconds": duration,
           "upgrades": len(upgrades), "retained_targets": len(state.index_intervals("lib")[0])}, flush=True)
    assert len(upgrades) == 300 and duration < 1


if __name__ == "__main__":
    if "--transfer" in sys.argv:
        transfer()
    elif "--single-package" in sys.argv:
        for varied in (False, True):
            for distinct in (False, True):
                single_package(distinct, varied)
    elif "--fragmented" in sys.argv:
        single_package(True, True, True)
    elif "--incomparable" in sys.argv:
        incomparable()
    else:
        run()
        run(True)
