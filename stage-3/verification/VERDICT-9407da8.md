# REJECT — initial independent Stage 1 review

Service revision: **9407da89c836207a9ab4e726ab05df656e66645a**. Reviewer: Factory Reviewer. Date: 2026-12-16. No implementation edits made. This verdict covers the full committed Stage 1 source and complete supplied requirements. It is not the official final harness result.

The revision violates the ordinary **1-second per-request** requirement at permitted concentrated data volumes. It cannot be accepted despite passing the independent functional, distributed-scale and sampled crash-durability checks.

## Blocking finding D2: concentrated-load latency

Run a 2 CPU/3 GiB service with 20 teams, 300 deployments, 3,000 released versions of one package, and 600 advisories for that package. Every deployment runs one affected version; all weekdays permit maintenance. The 600 ranges are `[null, 2999.0.0)` and only released version `2999.0.0` closes them. This is within all declared limits and produces 180,000 open exposures. The client is a separate container on the same internal network.

| Input | Expected | Observed |
|---|---|---|
| 50 simultaneous `GET /summary`, all deployments at `0.0.0` | Every request within 1s | Max **7.2613s**; correct responses |
| First `POST /plans`, day 0, slots 1000, same-current fleet | Response within 1s; 300 upgrades | **2.7880s**; correct 300 upgrades |
| 50 simultaneous summaries, deployments at 300 distinct released versions | Every request within 1s | Max **6.8475s**; correct responses |
| First plan for distinct-current fleet | Response within 1s | Client **timed out at 15.0132s**; no response observed |

Source areas: `State.read` summary iteration under the global request lock, and `State.options`/`State.plan` cold range work keyed by current version. The identical-current cache reduces repeated work but does not meet the cold-plan budget; distinct-current work is substantially larger. This is an observation of HTTP behavior, not a claim that a particular optimization is required.

Reproduce from repository root after building a new disposable container:

```sh
python3 stage-1/verification/client_driver.py --out '/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/reviewer-9407da8-20261216-1607' --phase concentrated
python3 stage-1/verification/client_driver.py --out '/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/reviewer-9407da8-20261216-1607' --phase distinct
```

The original container is stopped after evidence capture; the commands above document the exact original invocation and require a running reviewer-owned service for another execution. Use a new unique output directory when reproducing to preserve this evidence. Detailed build/start commands are in `evidence-9407da8/commands.json`; each phase's full Docker invocation is retained in its raw `commands.json`.

## Independently passing evidence

| Check | Observed |
|---|---|
| Clean exact-commit archive → Docker build | PASS, **5.8902s**; Python stdlib-only runtime |
| Resource/network/PORT inspection | 2 CPU, 3 GiB, `PORT=18123`; internal network; outbound IPv4 connection returns ENETUNREACH |
| 15 default HTTP scenarios | **757 requests**, all PASS, slowest **0.0864s** |
| Original D1 missing-path refusal replay | PASS on this SHA; original uncommitted failure preserved in initial-audit.md |
| Validation, precedence, token rotations, lifecycle/risk/exact days, pagination, randomized planner invariants | PASS in default suite |
| Re-signed semantic import corruption and atomic rejection | PASS, including invalid plan targets, windows, duplicates, underfill/day/slots and zero/negative-benefit boundaries |
| 50-way same-key/mixed-key mutations and plan races | PASS |
| Three SIGKILL/start cycles | Exact reads/export/success/refusal retries/token history preserved; startup-to-health **3.6193, 3.5737, 3.6499s** |
| Fresh second-container import | PASS; exact state and retry equivalence; old tokens remain unknown |
| Distributed maximum-volume fixture, 180 days | Functional PASS; 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories, 30 packages per deployment, 180,000 exposures and 180 plans |
| Distributed HTTP timings | Export **0.8833s**, import **6.1025s**, plan max **0.2656s**; import has 10s allowance |
| SIGKILL after full 180-day history | Exact export hash, reads and first/last plan retries preserved; health **4.9284s** |

All restarts target only the exact reviewer-created container. Recovery measurements include Docker command overhead. Initial host-to-internal-network health probing failed because Docker suppressed host published ports on that network; container-to-container HTTP and subsequent recovery probes establish readiness. The initial invalid startup measurement is not treated as a service failure or a successful 60-second startup measurement.

## Provenance and preserved outputs

- Image: `exposure-review:9407da8`, ID `sha256:e7fde7439dd591caf831ef44c859751e21b174aff28a5ec5c0636aaa020b20a7`.
- Service container: `b450f714d533bd5666be731da37e3c4a1db3e4d383831af3ec2701bb822e6711`.
- Internal network: `36bee39c254f02aa8d0f10e04828652a4e279d71ed863af5538ba57c73162946`.
- Build context: clean `git archive` of the exact service SHA, extracted to `/private/var/folders/x6/vhwdgp2s77l1gr657djqljph0000gn/T/exposure-9407da8-build-e54as7mk/stage-1`.
- Raw local evidence: `/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/reviewer-9407da8-20261216-1607/`.
- Compact reports/build logs: `evidence-9407da8/`. Raw file hashes/sizes are indexed in its manifest. Raw HTTP logs retain request bodies, keys, responses and timing, including the distinct plan transport timeout.

Verification source evolved to add diagnostics and further cases during review; each phase's report records its source SHA-256. The original default and concentrated outputs remain preserved. Added complete caller-matrix and atomic concurrent-scan/read cases have compiled but have not run on this initial revision; they are required in the corrected-revision rerun. This is not a partial-green acceptance.

## Limits and next action

No official final harness or independent quarter-loss/optimality result is claimed. The matrix distinguishes sampled runtime evidence from source-audited boundaries; all input combinations, all concurrency schedules, host power loss and hardware failures are not exhaustive. The container and its disk are retained locally after stopping. No later-stage source, publication, push or external upload occurred.

Implementer must correct D2 and provide another full committed revision. Reviewer must build that revision and rerun the complete expanded suite, both concentration variants, full distributed transfer/recovery and any checks affected by the correction. The coordinator's separate final isolated Stage 1 harness remains required after independent acceptance.
