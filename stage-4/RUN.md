# Run Exposure Stage 4

Build and start the self-contained API and offline dashboard from this directory:

```sh
docker build -t exposure-stage-4 .
docker run --name exposure-stage-4 -e PORT=8080 -p 8080:8080 -v exposure-stage4-state:/app/data exposure-stage-4
```

Open `http://localhost:8080/dashboard`. All assets and requests use this service.
Initialize with the specified `POST /_test/reset` body and enter its operations
token in the dashboard. `GET /health` is ready after journal recovery. `PORT`
selects the listening port and `DATA_DIR` defaults to `/app/data`. Use one process
per SQLite database. The image requires Python 3.12 and its standard library only.

A named volume retains state across container replacement. SQLite WAL with FULL
synchronization persists successful responses and completed keyed refusals before
acknowledgement. Import an actual `GET /_test/export` document through
`POST /_test/import` to migrate a prior stage; mounting its SQLite directory is
not a migration interface.

## Stage 4 behavior

The service adds advisory amendments/withdrawals, late exploitation flags, scans
up to 14 days behind the accepted high watermark, `known` with historical reads,
and inclusive risk acceptance intervals. `amended_day`, `withdrawn_day` and
`accepted_until` are present on their new response records. Plans continue to
leave installed software unchanged; only scans report actual installations.

`temporal.py` indexes scans, deployment changes and advisory revisions by effective
day and acceptance order. A late scan rebuilds affected exposure intervals.
Historical views use these indexes, rather than replaying the durable journal on
each read. Knowledge cutoffs select an accepted arrival prefix; only subsequent
scans effective by the requested day require recomputing earlier intervals.
Historical exploit flags use their effective `since`, subject to that prefix.

Risk acceptance suppresses overdue status and weight while preserving open and
exploited counts. Accepted exposures do not require plan filling. A dependency
with accepted risk remains available to a simultaneous legal bundle needed to
close another, unaccepted exposure. The inherited finite-domain bundle search
retains incoming/outgoing constraints, shared ecosystem slots, windows, freezes
and yanked-release exclusions. No global planning optimality is claimed.

`stage3_domain.py`, `stage2_domain.py` and `legacy_domain.py` isolate prior replay
semantics. Completed old status/body pairs remain exact, including after token
rotation, transfer and restart. New responses use Stage 4 normalization. A Stage 3
import preserves available historical reads and establishes separate late-scan
and knowledge floors at the imported highest day. Imports validate both the
checksum and replay consistency before atomic durable replacement. The checksum
is an integrity check, not authentication.

## Verification

From this directory:

```sh
python3 check_local.py
python3 -m unittest test_http -v
```

The first command runs application, migration, abrupt process termination and
50-thread retry regressions without a socket. The second needs permission to
bind a local HTTP listener and covers real HTTP concurrency/restart behavior.

With the existing official challenge checkout alongside `band-work/`, run its
unchanged sample functions and simulators using the in-process HTTPX adapter:

```sh
../../../starfield-buildathon-2026/.venv/bin/python verification/stage4-review/inprocess_samples.py /tmp/stage4-samples.json
../../../starfield-buildathon-2026/.venv/bin/python verification/stage4-review/quarter_checks.py --seed 29 --deployments 48 --packages 24 --advisories 90 --days 56 --out /tmp/stage4-quarter29.json
../../../starfield-buildathon-2026/.venv/bin/python verification/stage4-review/scale_checks.py /tmp/stage4-scale.json
```

These application checks exclude real HTTP transport, rendered dashboard checks,
Docker isolation and constrained CPU/memory. They are developer evidence, not an
independent reviewer ACCEPT or official harness result. The copied `dev-evidence/`
and older `verification/` directories are prior-stage history. Current evidence
is in root `results/stage-4-local/` and `STAGE-4-RESULT.md`.

After independent review, run the cumulative official isolated gate from the
workspace root, choosing a fresh output directory:

```sh
./scripts/harness.sh run --track exposure --repo "$PWD/band-work/result" --stage 4 --mode isolated --out "$PWD/band-work/checks/stage4-official-final"
```

This implementation has not passed that gate in the current restricted session.
The journal is not compacted, and full worst-case event histories, container
resource limits, HTTP timing and rendered browser behavior still require review.
