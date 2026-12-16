# Initial read-only audit, 2026-12-16

No acceptance verdict: implementation is uncommitted and container slot has not been granted. Repository HEAD at audit start: `9cebd53060ca74cff975647f0df322f5b0006f2a` (predates Stage 1 implementation).

Current working-file fingerprints at reproduced defect:

- `stage-1/domain.py`: `f4cfda68cc8a966ad6db8cd576d49e6be387b7cdf39908ed6bbabb27594fd439`
- `stage-1/service.py`: `669aac6cc7a92545e0ef2d401db50a600187cedafa2bee30f2ee5397d49d22c2`

## D1: Missing-path refusal not retained for retry

§12 requires first completed refusal to be replayed for the same caller/key/path/body. §4 places path validation before replay; once the referenced advisory exists, validation passes and the original refusal must still replay.

In-memory reproduction (no HTTP/container execution):

1. Construct State with empty fleet and feed/scanner/ops tokens.
2. `State.write('role:feed', '/advisories/A/exploited', 'retry', b'{"day":0}')`.
3. Publish advisory A with another key at day 0.
4. Repeat step 2 unchanged.

Observed stdout preserved verbatim:

```text
first 404 {'error': {'code': 'not_found', 'message': 'not found'}}
repeat (200, {'advisory': {'advisory_id': 'A', 'package': 'p', 'ranges': [{'introduced': None, 'fixed': None}], 'severity': 1, 'likelihood': 1, 'published_day': 0, 'exploited_day': 0}})
```

Expected second response: original `404 not_found`; advisory remains unexploited. Cause: route/path lookup raises before retry record handling. Reported directly to implementer and coordinator. HTTP regression prepared as `path_refusal_replay`; requires recheck on full committed correction.

## Design audit observations

Current design uses Python exact integers/numeric version tuples, an operation-wide lock, SQLite WAL with FULL synchronous commit before response, and deterministic journal replay on recovery/import. These are source observations, not runtime verification. Full-scale planning and replay/import cost need measurement. The full-scale workload intentionally constructs 180,000 simultaneous open exposures and 180 plans; it may reveal a one-second planning or ten-second import limit.

The token-selector sentence is malformed. Reviewer and implementer independently agree on one of `team_id` or `role` where role is feed/scanner, plus token/day, based on the example and surrounding caller description. Body validation precedes replay, as explicitly specified in §4. Team interpretation resolved without a human question; runtime behavior still requires verification.

Prepared scratch suite compiles under local Python. Its default cases, restart option and scale option have not yet run against a service. Every matrix row lacking actual observations remains unverified.
