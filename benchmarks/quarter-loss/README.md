# Stage 1 quarter-loss benchmark

Measured current service revision 6982ebe518b759969a6953f96fdc97179ac4d281 against a separate implementation of the specification’s starting policy. Both use the same API/storage/domain code; only plan selection differs. Official world_1 simulator, three fixed seeds, default 200 deployments / 8 teams / 60 packages / 400 advisories / 90 days. Each run starts with fresh process/database.

| Seed | Starting loss | Current loss | Reduction |
|---|---:|---:|---:|
| 1701 | 70,978,768 | 40,610,977 | 42.78% |
| 2903 | 42,587,950 | 22,636,803 | 46.85% |
| 4517 | 61,764,380 | 30,862,173 | 50.03% |

Mean per-quarter loss reduction: 46.55%. All six simulator runs and end-of-quarter audits PASS. Maximum measured ordinary-request latency: 0.18 seconds.

These are local host measurements, not resource-isolated acceptance or held-quarter grading. Three seeds are a small sample. The starting-policy implementation shares service code, so comparisons isolate policy but do not independently validate all common implementation behavior. No candidate was tuned on these seeds. Retain them as an evaluation set for the next proposed policy and use separate seeds for development. No service source changes were made.

## Reproduce

Set EXPOSURE_WORKSPACE to the absolute workspace containing starfield-buildathon-2026 and band-work/result. From that workspace, run:

```sh
EXPOSURE_WORKSPACE="$PWD" starfield-buildathon-2026/.venv/bin/python band-work/result/benchmarks/quarter-loss/run.py
```

The runner writes local logs/results into .cache/quarter-benchmark and terminates only the subprocesses it creates. Save earlier outputs before rerunning.

## Decision

Keep the existing planner as the measured reference. A bounded next experiment should vary only maintenance-window urgency or deadline-aware scoring, reject any rule/latency violation, and compare loss on separate development seeds before evaluation. More complexity is not yet justified by an observed comparative gain.
