# D3 focused transfer correction

The independent full review rejected service
`d3277cd032b7e60135499e2b8c2662e3081740cc` for importing its actual 180-day
HTTP export beyond the 10-second limit (client timeout at 15.1111s). Evidence
commit `335754921e5c0e1425c61c5fcef73327be4acfe4` retains that failure and the
passing API/browser/migration/recovery checks. The owner's 18 December continuation
authorized this focused correction. Stage1 remains frozen; no later-stage material
was opened. This note supplements, and does not rewrite, initial-cycle history.

## Profile and smallest change

Before editing, replayed the actual export's first 3,900 setup records on the host
in 1.1353s, then cProfiled validation of its first saved plan. Validation took
0.209s; `eligible()` took 0.196s, including 180,000 list appends. Underfill checking
regrouped every open exposure before skipping all 300 already selected
deployment/package pairs. Per-upgrade validation was small in this fixture.

`domain.py` now gathers active advisory IDs through the existing package index and
accepts excluded pairs in eligibility enumeration. Saved-plan underfill validation
passes its selected pairs, so they are excluded before gathering advisories.
Unselected packages still receive the same closure test, including zero-severity
exposures. A small independent exposure fold checks that eligibility is equivalent
across exclusions, windows, freezes and scan changes. No persistent cache or
additional invalidation scheme was introduced. Live planning uses the same eligible
set; its policy, version ordering and response text are unchanged.

Checksum, nested schema, caller/path/body/key/status/response replay checks, legal
upgrade checks, semantic slot counting and underfill validation remain active.
Legacy replay, HTTP/storage/dashboard modules and verification files are unchanged.
After correction, the same sampled plan validation took 0.055s under cProfile
(`eligible()` 0.041s). Setup for that measurement took 1.6497s; these are host
observations, not a controlled benchmark. The after-profile is retained in
`dev-evidence/d3-profile-after.txt`.

## Commands and measured results

From `stage-2/`:

```
python3 -m unittest test_import_replay test_stage2 -v
python3 d3_replay_check.py '/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/reviewer-stage2-d3277cd0-20261217-1455/distributed/large-export.json' --out dev-evidence/d3-replay-development.json
```

The first command passed 16 tests in 14.060s. It included ten existing cumulative
`ServiceTests` because the new test module initially imported that class directly;
the helper import was then changed to a module alias to avoid future duplicate
discovery. Six focused tests cover eligibility equivalence, re-signed plan
corruption/atomic rollback, mixed-ecosystem identity/text, shared slots/yanks/freezes,
16 randomized legality/underfill fixtures and genuine legacy response continuity.
Re-signed corruptions omit still-eligible plain upgrades, duplicate a pair, or
replace its target with the current version; all fail with 422 and preserve the
original export. Valid export re-import succeeds.
After the helper-import cleanup, the two new regressions passed in 0.757s;
Python compilation and `git diff --check` also passed.

The actual 8,468,428-byte export has SHA256
`26cf416029a0d27cada85eaafd84be2406360ff9bd8c6b34f50e81474d8bdee2`.
Host Store import including SQLite replacement took **5.1606s**; durable reopen
took **4.4486s**. All 4,080 original status/body responses replayed exactly with
current caller tokens. Re-export was identical; all plans/exposures/summary were
identical after reopen. Summary: day179, 180,000 open/overdue exposures, zero
exploited, risk450,000,000. The JSON report records exact timings/provenance.

The failed baseline import and initial verifier fixture failure remain untouched.
No failing product result was discarded. No Docker/heavy check or duplicate full
browser suite was run by implementer. These host measurements do not establish the
2CPU/3GiB HTTP deadline. Reviewer must independently check the exact committed
revision's actual-export import, restart, affected transfer/corruption and replay
semantics, and reuse valid unchanged full-spec evidence for an explicit verdict.
Coordinator owns the official cumulative isolated Stage2 harness and final freeze.
Stages3/4 stay gated. Models and individual approvals are unchanged; no autonomous
eligibility, later-stage success or external publication is claimed.
