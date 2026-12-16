# Run Exposure Stage 1

From this directory, build and start without additional setup:

```sh
docker build -t exposure-stage-1 . && docker run --name exposure-stage-1 -e PORT=8080 -p 8080:8080 exposure-stage-1
```

`GET http://localhost:8080/health` is ready after durable state recovery. Initialize
the fleet with `POST /_test/reset` using the specification's reset document.
All regular endpoints require the specified bearer token and mutation requests
require an `Idempotency-Key`.

The service uses Python 3.12 and its standard library only. It needs no network
access at runtime. `PORT` sets the listening port. `DATA_DIR` defaults to
`/app/data` in the image; SQLite state remains in the container writable layer
across `docker restart`, including an abrupt process kill. To retain state when
replacing a container, add `-v exposure-state:/app/data` to `docker run`.

## Design

HTTP workers serialize domain operations under one lock. SQLite WAL transactions
with `synchronous=FULL` commit each new completed mutation response before HTTP
acknowledgement. A journal contains the validated reset and ordered request and
response history, including refusals with valid keys. Recovery deterministically
replays it into indexed current state. Token rotation keeps the caller identity,
old token reservation and retry history. Reads and exports use the same lock.
Reset and import replace the durable journal atomically in one transaction.

All day and risk arithmetic uses Python integers; versions compare integer tuples.
Scans alone replace installed packages. Open exposure start/deadline records persist
while a deployment remains affected, including changes between affected versions.
The planner unions overlapping advisory ranges into released-version index
intervals. Difference-array sweeps calculate target risk and current exposure
closures; suffix maxima share best-target work across installed versions with
the same exposure/overdue sets. Targets dominated by later releases affecting a
subset of their advisories are removed before scoring. Scores are aggregate exposure weight closed minus
the weight of newly introduced exposures. It selects one target per deployment and
package, then ranks those candidates for the day's available slots. It fills slots
whenever another eligible package upgrade can close an exposure, even at zero weight.
Planning never mutates installed software.

Summary reads share a lazily calculated exact snapshot. Successful mutations
invalidate it, including same-day scan/change/exploit operations and day advancement;
reset/import reconstruct it from the restored state. Concurrent reads therefore
pay for one fleet traversal, then use the same consistent result.

Export uses a versioned journal envelope with SHA-256 integrity and replay
validation of every recorded response. Historical plans validate against the
planning invariants without recomputing optimization. It includes token history and all completed
keyed responses. Import rejects malformed or inconsistent documents atomically.
The checksum is integrity validation, not an authentication boundary; the test
endpoints are intentionally unauthenticated as specified.

The service is a single process with multiple HTTP workers; do not run multiple
processes against the same database. The journal is not compacted, so recovery and
state-transfer costs grow with request history. Development checks run with
`python3 -m unittest discover -s . -p 'test_*.py' -v` from this directory.
`python3 benchmark.py --single-package` measures the concentrated 3,000-release /
600-advisory / 300-deployment regression, identical and distinct installed versions,
varied exposure groups, cold planning and 50 synchronized summary reads.
`python3 benchmark.py --transfer` measures a synthetic 180-day journal replay.
`python3 benchmark.py --fragmented` and `python3 benchmark.py --incomparable`
exercise ten-range advisories and non-dominated target sets respectively.
These host checks supplement independent container verification; they do not establish
resource-limited HTTP timings on their own.
