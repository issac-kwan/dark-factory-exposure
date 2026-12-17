# Stage 2 initial-cycle development evidence

This is the implementer's bounded initial handoff, not an independent verdict or
an official harness result. Stage 1 is frozen at tree
`932512dce85c50be7020f46356601fa6049935f9`. No Stage 1 file or inherited
`stage-2/verification/` tracked file was changed. The old `DEVELOPMENT.md` and
`verification/` are preserved Stage 1 history; this document covers Stage 2.

## Design and bottlenecks recorded before implementation

Retain the single-process threaded HTTP adapter, serialized durable SQLite journal
and indexed exact-risk calculations. Package keys become `(ecosystem, name)`;
`versions.py` separates semantic identity/comparison from original record text.
The planner uses deterministic greedy shared package/target groups, includes free
joins, excludes yanked targets and frozen deployments, and fills useful remaining
slots even at zero/negative benefit. No new optimizer research was undertaken.

The unchanged frozen domain was copied into `legacy_domain.py` for validating a
real old export and preserving all original completed responses. A Stage 2 export
retains an optional legacy base plus new request/response journal records, so old
responses do not get rewritten to ecosystem-bearing shapes during later replay.

Bundled HTML/CSS/JS provides the required offline dashboard, exact decimal text,
safe DOM rendering, initial/auth-failure hiding, filter/refresh retention, and
empty/error states. Anticipated bottlenecks were ecosystem range comparisons,
shared-group selection, migration/replay, concurrent summaries and browser integer
precision. The representative volume fixture was checked early.

## Measured local checks

| Command from `stage-2/` | Observed result |
|---|---|
| `python3 scale_stage2.py` | PASS: 300 deployments, 3,000 releases across four ecosystems, 600 advisories, 180,000 exposures. Twelve slots produce 909 upgrades. Plan 0.15431s, cold summary 0.05281s. |
| `python3 -m unittest test_versions -v` | PASS: ecosystem orders/equivalence and grammar, including numeric wren prerelease newer than alphanumeric. |
| Focused four new API/migration/planning scenarios plus two version tests | Six tests PASS in 9.823s. |
| `python3 -m unittest discover -s . -p 'test_*.py' -v` | Approved complete pass: 19 tests PASS in 16.333s. Includes HTTP concurrency/SIGKILL recovery, cumulative API checks, new identity/yank/freeze/shared-slot checks, 16 randomized shared-slot fixtures, actual legacy import/retry/restart, and preserved Stage 1 replay oracle. |
| `<official-package>/.venv/bin/python browser_check.py` | PASS: initial hidden fleet, ops access, first 50 rows match API, exact 25-digit days/deadlines, ecosystem filter, refresh retention, mobile no overflow, non-ops auth clears fleet, empty fleet, no external requests. Thirteen same-origin browser requests, no page errors. |
| `python3 migration_check.py` | PASS: actual frozen Stage 1 HTTP export with 12 completed records (four 201, five 200, one each 403/404/409), role and team callers, feed/scanner/team rotations, every old response checked, then continuation and Stage 2 export/import/restart. |
| Python compilation, `node --check dashboard/app.js`, `git diff --check` | PASS. |

The preserved Stage 1 exhaustive scoring oracle verifies the isolated legacy
engine, rather than claiming new shared-slot policy optimality. The new shared-slot
checks verify legality, slot counting and no underfill; the independent reviewer
must supply the separate full specification/browser verdict.

## Actual old-service fixture and browser artifacts

The initially supplied Stage 1 fixture had eight success responses and no refusals.
It imported and replayed successfully in the focused pass. To fill that coverage
gap, `migration_check.py` launched only its own frozen Stage 1 service with
`python -B` and a temporary data directory, captured its actual HTTP export, then
stopped that exact subprocess. It did not generate a new-format substitute or
change Stage 1 files. The captured bytes are `dev-evidence/stage1-export.json`;
provenance and counts are in `dev-evidence/migration-development.json`. Its SHA-256
is `5b8c4c69f49157f2feac18bcfc536f17d44dbfd03fc79a5ed5fac86fafba488b`.
All fixture tokens are synthetic local test values.

`dev-evidence/browser-development.json` records the browser checks. Desktop,
mobile, auth-error and empty-state screenshots are adjacent. The extreme decimal
fixture deliberately makes long day values wrap; every displayed integer remains
exact. The images were inspected locally.

## Preserved failures and practical limits

Default sandbox runs of localhost checks were denied before service startup.
Normal approved reruns passed. The first complete suite therefore recorded one
localhost-bind error with the other 18 tests passing; the approved complete pass
then passed all 19. The first approved browser run reached refresh verification,
then its string polling predicate hit the page's CSP. The verifier was changed to
an arrow function; CSP was retained. See the preserved browser setup-failure note.
These failures are not represented as passing service runs.

No Docker/heavy check or official Stage 2 harness was run by the implementer. Host
timings do not establish constrained 2 CPU / 3 GiB HTTP limits. The service remains
one process per database, with an uncompacted journal and integrity checksums
rather than authenticated export provenance. Independent exact-image browser/API,
resource-limit, cumulative transfer/restart and full acceptance checks remain.
No minimum quarter loss, hidden-test success or autonomous eligibility is claimed.

The owner authorized one initial implementation/review cycle. After the first
complete independent verdict with defects, report and stop with this local work
intact; do not automatically correct it. No Stage 3/4 material was opened and no
source/evidence was externally published.
