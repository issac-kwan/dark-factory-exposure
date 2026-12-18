# REJECT — Stage 2 independent review

Reviewed service revision: **d3277cd032b7e60135499e2b8c2662e3081740cc**.

The complete independent review found one blocking performance defect: importing a valid actual 180-day export exceeded the 10-second limit and timed out after **15.1111 seconds**. No production changes were made. The 18 December continuation permits a separately coordinated focused correction; this verdict does not accept the revision.

## D3: valid 180-day import exceeds its timeout

Fixture: 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories, 30 installed packages per deployment, 180,000 open exposures and 180 daily saved plans. All values are within the supplied limits. Each plan has 300 shared-slot wren upgrades; plans do not change installed software. Setup and every plan were accepted through HTTP on the reviewed image. The service itself produced the imported export.

Expected: `POST /_test/import` returns 204 within 10 seconds, preserving the exported service behavior. Observed: no response before the client's 15-second socket timeout. The logged elapsed time was 15.111077485 seconds. The later concentrated fixture could proceed, so this report does not claim permanent corruption or an exact eventual import completion time.

Raw evidence directory:
`/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/reviewer-stage2-d3277cd0-20261217-1455/distributed/`

`http.jsonl` contains all accepted setup/plans, the 200 export and the timed-out import; `large-export.json` is the actual 8,468,428-byte exported document; `client.log` preserves the full traceback; `commands.json` and `phase-result.json` preserve exit 1. The committed `evidence/raw-evidence-index.json` hashes every raw file. The large export and full HTTP bodies remain local at their indexed paths.

Reproduce using these verification files with a new disposable exact-image instance and a new output directory:

```sh
python3 stage-2/verification/stage2-review/driver.py --phase build --out <new-absolute-output-directory>
python3 stage-2/verification/stage2-review/driver.py --phase distributed --out <same-output-directory>
```

The driver archives the full reviewed Git SHA, builds only stage-2, enforces 2 CPU/3 GiB, selects nondefault PORT 18123 and an internal Docker network, and runs the independent client in that network. This is a replay/transfer performance finding, not a claim about a specific root cause. Inspect journal replay and saved-plan validation without weakening import integrity or original response preservation.

## Completed checks

| Area | Observation |
|---|---|
| Exact image/offline/runtime | Image `sha256:097b243d4152a3ad7aecea7ea6a43cbbf2c6e0d9b436bd2a660ff9baf31dfca5`; startup 4.1822s; inspected CPU/memory/internal network; outbound connect failed errno101 |
| Ecosystems/versions/identity/text | Independent comparator 549 self-checks; API grammar/order/equality, original spelling, cross-ecosystem records and filters pass, including numeric-newer-than-alpha wren |
| Planning/yanks/freezes | 24 independently checked mixed fleets, semantic slot groups, eligibility/underfill, zero severity, freeze boundaries, yank availability, scan-only installed state pass |
| ACL/validation/retries | 12 API groups pass using the separate valid-fixture precedence rerun; 1,917 initial and 22 focused HTTP requests; no ordinary over-budget request |
| Transfer validation | Invalid documents and re-signed response corruption rejected atomically; small new-format round trips pass |
| Genuine Stage1 migration | Reused provenance-audited actual frozen Stage1 HTTP export: 12 records with 200/201/403/404/409 and caller rotations. All original status/body replays pass before/after continuation, re-export/import and SIGKILL. Independent accepted-event state fold matches migrated current state |
| New Stage2 durability | Three SIGKILL/restart cycles preserve snapshots, success/refusal keys, yanks/freezes and rotated callers; ready in 3.6347–3.7403s. Import into a fresh second container passes |
| Concurrency | 50-client keyed races and 50 simultaneous summary reads pass; sampled interleavings only |
| Browser | Real Chromium: required DOM/API first50 order/fields, five filter options, refresh retention, state precedence, exact 31-digit day, initial hiding, non-ops/unknown/empty auth clearing, empty and network recovery, labels/focus, same-origin-only requests and no page errors pass |
| Visual | Inspected desktop1440/mobile390, empty, visible auth/network errors. Layout is coherent, readable and responsive; fleet content is absent during errors. Huge decimal wraps while retaining its exact text |
| Distributed volume | 180 plans; plan max0.5382s, summary max0.0949s, export0.7242s. All observed ordinary requests <1s. **Import >15.1111s: FAIL** |
| Concentrated volume | 3,000 wren releases, 600 advisories, 300 distinct installed versions, 180,000 exposures: plan0.1794s; 50-summary max0.0764s; export0.1469s/import1.3859s client-operation timings; PASS |

The full requirement mapping is in `requirements-matrix.md`. Commands, raw results, image/container inspect output, sampled memory, original failures and screenshots are copied compactly into `evidence/`. Memory samples were 11.43 MiB after small recovery, 147.4 MiB during the distributed import and 94.08 MiB after concentrated transfer; these are not peak measurements. All are within the enforced 3 GiB limit.

## Evidence and limits

Preserved verifier issue: the first API retry case changed freeze day to1 but left from0, incorrectly expecting409. Service correctly returned422 because body validation precedes replay. Only that fixture was corrected, and only its affected group rerun. Original failed output remains in `evidence/api/`; passing replacement is `evidence/precedence/`. This is not a service defect.

Original browser case snapshots were taken after recovery, so `auth-failures.png` and `network-error.png` show recovered pages. Focused `evidence/browser-errors/*-visible.png` captures the actual error states before recovery. No full browser/API suite was duplicated on resume. Sandbox permission failures and interruptions remain documented in `VERIFIER-NOTES.md`.

Legacy fixture SHA256: `5b8c4c69f49157f2feac18bcfc536f17d44dbfd03fc79a5ed5fac86fafba488b`. Its capture code/tree/report were audited; reviewer independently exercised it rather than generating another old-service export. Only synthetic test tokens occur in evidence.

No exhaustive schedule exploration, hardware power-loss test, complete assistive-technology audit or minimum loss claim is made. Prior valid frozen Stage1 evidence was reused with cumulative affected regressions. Coordinator owns the separate official cumulative isolated Stage2 harness and final stage freeze; its result is not implied here. Reviewer has not read Stage3/4 materials.

Reviewer stopped both reviewer-owned service containers after evidence capture. Their disks/images and the internal network remain for local inspection. Verification writer and heavy-check slots are released with the full attributable verification commit handoff. Stage1 tree remains `932512dce85c50be7020f46356601fa6049935f9`; production/root files were not edited by reviewer.
