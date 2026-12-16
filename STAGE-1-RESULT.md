# Stage 1 delivery — 16 December 2026

Stage 1 implementation is complete and passes the available acceptance checks.
Tested service revision: `6982ebe518b759969a6953f96fdc97179ac4d281`.
This is supervised development, not an autonomous scored run. Stage 2 has not started.

## Official harness

Following the official participant guide, from the workspace root:

```sh
scripts/harness.sh run --track exposure --repo "$PWD/band-work/result" --stage 1 --mode isolated --out "$PWD/band-work/checks/stage-1-official-final-01"
```

Result: 8 collected, 8 passed, no failures/errors/skips. Highest contiguous stage 1;
claimed stage 1. Automatic next-stage probe fails as expected. The output directory
is preserved; use a NEW output directory to repeat. Compact official report and
Stage 1 log are in `stage-1/verification/evidence-final/`.

## Supplementary verification

The corrected service's independent default report passes 17 scenarios (1057
requests). Subsequent isolated 2 CPU / 3 GiB checks pass concentrated identical
and distinct installed versions, fragmented and incomparable advisory ranges,
summary cache invalidation, range oracle, mixed refusals/reads, maximum distributed
volume and 180-day state transfer. Large-history SIGKILL recovery and exact state/
retry checks pass; recovery-to-health is 5.263 seconds. Outbound access is blocked.
Verification drivers now isolate generated idempotency keys, seed mixed-load data
in the same invocation, and retain separate output directories. Earlier failures
remain preserved. No production changes were needed in this completion cycle.

## Limits and packaging

The official shipped suite is partial; this is not a guarantee of hidden-test success.
Supplementary fixtures sample boundaries and concurrency; hardware power loss is
not simulated. The full local raw evidence remains under band-work/checks/.

The official offline eligibility check reports ONE remaining issue: authentic
`room.json` is missing. Download the full real BAND session unchanged; do not replace
it with constructed message JSON. Submission packaging is incomplete until that
export is present and the eligibility check passes. No source or evidence was pushed.

Build/run instructions: `stage-1/RUN.md`. The existing journal replay architecture
is retained; no rewrite or further optimizer development was undertaken.
