# Local development evidence

These are implementer checks, separate from the independent reviewer verdicts in
`verification/`. All timings below were measured on the development host; no
resource-limited container acceptance is claimed here.

## Preserved failures

Initial planner work at 300 deployments / 3,000 releases / 600 advisories took
1.6125 seconds with 54,000 exposures. Candidate-effect caching reduced that
distributed fixture, but missed permitted one-package concentration. On service
revision `9407da89c836207a9ab4e726ab05df656e66645a`, a one-package fixture with
3,000 releases, 600 advisories and 180,000 exposures took 7.5034 seconds for a
plan. Fifty serialized summary readers took 8.0828 seconds overall and 6.8018
seconds for the slowest request. These exceeded the one-second ordinary-request
budget. The reviewer independently reproduced container failures for both
identical and distinct installed versions; see `verification/VERDICT-9407da8.md`.

Initial 180-day synthetic journal replay took 6.9404 seconds. Package-indexed
saved-plan validation reduced it to 4.3143 seconds before D2 correction.
Initial localhost-bind and Git-index writes hit sandbox denials; normal approved
reruns succeeded. Failures and earlier source history were retained.

During D2 development, a ten-range fragmented fixture first measured 0.9378
seconds, then 1.3929 seconds after a backward-sweep change, which failed the host
benchmark. A profiled run also failed at 1.4294 seconds; profiling adds overhead
and that number is not a production latency measurement. A further adversarial
fixture with 3,000 incomparable advisory sets measured 1.5472 seconds. Both
additional slow cases were retained and corrected before the handoff.

## D2 correction

Merged release-index intervals prevent overlap double-counting. Difference-array
sweeps calculate the risk at each target and the count/weight of current exposures
it closes. Suffix maxima share best-target queries across installed versions.
Targets dominated by later releases with affected-advisory subsets are pruned;
equal-cardinality masks use exact set lookup. Equal-weight active exposure groups
use exact integer population counts, while mixed weights retain interval sweeps.
Existing overdue exposures retain their multiplier; new exposures begin without
it. A zero or negative score is still eligible whenever an exposure closes.
Summary reads share one exact snapshot, invalidated by mutation/day advancement.

From `stage-1/`:

```sh
python3 -m unittest discover -s . -p 'test_*.py' -v
python3 benchmark.py
python3 benchmark.py --single-package
python3 benchmark.py --fragmented
python3 benchmark.py --incomparable
python3 benchmark.py --transfer
```

The final development suite passed **13 tests in 5.238 seconds**, including
actual HTTP concurrency and SIGKILL recovery, 240 comparisons with an independent
exhaustive scoring oracle over 60 randomized fleets, explicit zero/negative
benefit slot filling, overlapping/null ranges, numeric version boundaries and
same-day summary-cache invalidation. Existing refusal, rotation, import and
exposure-continuity checks also passed.

Measured D2 host regressions, all with 3,000 releases / 600 advisories / 300
deployments and 50 synchronized summary readers:

| Fixture | Open exposures | Cold plan seconds | Slowest summary seconds |
|---|---:|---:|---:|
| One package, identical versions | 180,000 | 0.09437 | 0.05576 |
| One package, 300 distinct versions | 180,000 | 0.09203 | 0.05590 |
| Varied ranges, identical versions | 180,000 | 0.08956 | 0.05516 |
| Varied ranges and distinct exposure groups | 112,900 | 0.10057 | 0.03643 |
| Ten fragmented ranges, distinct versions | 90,000 | 0.16676 | 0.02739 |

The incomparable-set fixture retains all 3,000 targets, uses up to eight ranges per
advisory, and measures **0.72937 seconds** for 300 upgrades. The corresponding
command asserts the one-second host planning budget. These regressions exercise
both dominance pruning and its absence. Earlier sweep-only measurements of the
four principal fixtures were 0.08908/0.08791/0.08847/0.44799 seconds respectively;
they are retained as development history, rather than final-source timing.

The earlier distributed fixtures measured 0.05967/0.05485 seconds cold/warm at
54,000 exposures and 0.12472/0.10888 seconds at 180,000 exposures after correction.
The synthetic 180-day transfer fixture has 4,080 journal records, 180,000 planned
upgrades and 180,000 open exposures. Export is 13,499,089 bytes; measured checksum
export was 0.31833 seconds and replay validation 4.38357 seconds. A previous
development iteration measured 0.31416/4.21368 seconds. This does not
measure complete HTTP/SQLite import latency.

Independent container functional, concentrated/distributed scale, full transfer
and abrupt-restart rechecks, followed by the coordinator's isolated official
Stage 1 check, remain required for final acceptance.
