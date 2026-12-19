# Stage 4 implementation — acceptance blocked

On 19 December 2026, the current Codex session implemented Stage 4 in `stage-4/`
from the pre-existing untracked Stage 3 copy. This is supervised development,
not work attributed to a BAND seat. Stage 1–3 tracked files remain unchanged;
existing untracked Stage 3 reviewer probes were preserved.

## Delivered behavior

- Advisory amendments and permanent withdrawals, normalized amendment/withdrawal
  fields, severity-dependent fix-by dates and same-day exposure transitions.
- Late exploitation `since`, late scans with a 14-day bound, preserved latest
  installed state, and effective-day exposure reconstruction.
- `known` arrival-prefix history alongside `as_of`, with late scans and flags
  reflected according to the selected knowledge boundary.
- Inclusive, overlapping team/ops risk acceptances. Accepted exposures retain
  their open/exploited counts, carry `accepted_until`, and have zero risk and no
  overdue status. Plans omit accepted exposures from required filling and still
  allow accepted dependency upgrades needed by an unaccepted exposure.
- Stage 3 state takeover with exact completed responses, preserved available
  historical reads, distinct migration floors, durable continuation and atomic
  import validation. Stage 1/2 replay remains isolated.

The implementation and reproduction details are in `stage-4/RUN.md`. The new
regressions are in `stage-4/test_stage4.py`. Older copied development evidence and
reviewer verdicts are historical, not Stage 4 acceptance evidence.

## Recorded checks

The root `results/stage-4-local/` directory preserves application-only reports.
The requirements matrix is `stage-4/verification/stage4-review/requirements-matrix.md`.

- `python3 stage-4/check_local.py`: 37 tests pass, including 13 new Stage 4 tests.
  This explicitly excludes the real-HTTP test module, which cannot bind a listener
  in this session. Abrupt process termination, durable reopen, 50-thread retries,
  semantic import rollback and genuine Stage 3 subprocess export were exercised.
- Unmodified official samples invoked through the in-process HTTPX adapter:
  Stage 1 8/8, Stage 2 11/11 application cases, Stage 3 6/6, Stage 4 6/6.
  The additional Stage 2 rendered-dashboard case is blocked, rather than passed.
  These are not official harness acceptance results.
- Official Stage 4 world audits: the sample seed 5 quarter, plus seed 17
  (40 deployments / 70 advisories / 42 days) and seed 29 (48 deployments /
  90 advisories / 56 days), with the latter two using interrupted upgrades.
  All requested historical days and generated knowledge cutoffs passed.
- Focused unconstrained domain timings at 20 teams / 300 deployments / 100
  packages / 3000 releases / 600 advisories / 30 installed packages and 180,000
  open exposures: amendment fanout 0.003 s, late scan 0.222 s, current summary
  0.175 s, historical summary 0.534 s, known summary 0.422 s, 1000-slot plan
  0.457 s. The fixture has one deployment scanned daily across 180 days and 299
  initial scans; it is not the maximum possible event history. These timings
  exclude HTTP, durable writes, container constraints and memory verification.

An earlier focused known-summary measurement was 2.041 seconds. The implementation
now reuses unaffected effective-time intervals for knowledge reads and avoids
constructing full exposure response objects to total a summary. Before/after
reports are retained. Early development method-resolution failures were corrected;
the final local test run is authoritative for the resulting source.

## Blockers and release status

Docker access returned `permission denied while trying to connect to the docker
API at unix:///Users/kwanchingnam/.docker/run/docker.sock`. The real HTTP test
returned `PermissionError: [Errno 1] Operation not permitted` when binding
`127.0.0.1`. The managed session does not allow requesting a sandbox override.
Working host credentials were not replaced or reconfigured.

Consequently, no Stage 4 image build, constrained-container timing, rendered
browser check, official isolated harness, independent reviewer ACCEPT or final
all-stage check has been completed in this session. The full worst-case history,
resource use and import/recovery budgets remain unverified. The existing plan's
release gates remain in force: Stage 4 is not frozen, committed or pushed.
Implementation completion does not constitute final stage acceptance.

Next release work is to give the configured reviewer the current implementation
and complete requirements, obtain an exact-revision verdict, run the cumulative
isolated harness with permitted Docker access, resolve failures, and then freeze
and push under the existing authorization. Submission packaging remains separate.

## Acceptance follow-up

A further request to obtain full acceptance rechecked Docker access; it remains
denied by the managed sandbox. The 37 local tests passed again; see
`results/stage-4-local/unit-recheck.log`. No new application defect was established
by that recheck, and no additional acceptance is claimed.

The workspace script `scripts/accept-stage4.sh` now provides a reproducible host
technical acceptance run. It checks Docker/listener access, preserves a source
manifest, runs the local and real-HTTP suites, then runs and validates cumulative
Stage 4 and all-stage isolated harness reports with no skipped cases. Each run
uses a fresh evidence directory and stops on failure. It does not change Git
history, push, freeze, or manufacture independent review. Shell syntax and its
help path passed. Execution here stopped at the Docker preflight; evidence is
in `band-work/checks/stage4-acceptance-KTNdbCa3/` under the workspace.

Run `./scripts/accept-stage4.sh` from the workspace in a normal Terminal with
Docker access. A successful technical run still requires the independent
exact-revision review and resource/full-spec gates described above before final
acceptance. This follow-up does not waive those gates.

## Owner-authorized checkpoint push

The owner subsequently requested pushing the current work to GitHub before full
acceptance. This explicitly supersedes the earlier push gate for this checkpoint
only. The checkpoint does not freeze Stage 4 or establish an independent ACCEPT,
container/browser verification, or an official isolated harness pass. All pending
checks above remain required. The host acceptance runner is included in
`scripts/accept-stage4.sh`; `EXPOSURE_WORKSPACE` may select the workspace containing
the official challenge checkout and harness wrapper.
