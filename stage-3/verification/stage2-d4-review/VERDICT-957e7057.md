# ACCEPT — Stage 2 rendered state correction

Reviewed service: `957e705789d3d3dc850c85ff7bfd3eec0bb051cf`.

The independent reviewer executed the focused Chromium check on a clean archived image. All six recorded groups pass, including rendered `inner_text()` values `open`, `overdue`, and `exploited` on desktop and mobile, with computed `text-transform: none`. This closes D4. The coordinator finalized this report and evidence commit at the owner's explicit request after the reviewer became dormant; this is not a reviewer-authored commit or a new browser execution by the coordinator.

## Evidence and provenance

Raw directory: `/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/reviewer-stage2-d4-957e7057-20261218-1145/`.

Exact archived image: `sha256:12f9a0dbc0537b0afeada2b5ef32052b18435d3a9ba875c3d70e6b4fbdfc6e05`. Recorded readiness: 0.9896 seconds. The driver enforces 2 CPU / 3 GiB, nondefault PORT and an internal Docker network. Build/inspect/network/commands and browser results are preserved in `evidence/`; the hash index identifies the complete raw files. Browser and stop phases both returned zero. Recorded final container state is exited, not running, PID 0; no additional shutdown was performed by the coordinator.

The sole production change from `7cc97be16240175ba277789a18f7987f0574c6f7` is `.badge` CSS `text-transform:capitalize` becoming `none`. Other CSS, JavaScript, HTTP/domain/version/storage/legacy code and Dockerfile are unchanged. Frozen Stage 1 tree remains `932512dce85c50be7020f46356601fa6049935f9`.

## Independent affected results

| Check | Result |
|---|---|
| Desktop and mobile rendered fields | All package/version/deadline/state and five summary values match the actual API using inner_text; all three states are lowercase |
| State precedence | Exploited exposure also overdue renders exploited; ordinary overdue/open fixtures render their exact labels |
| Refresh | Token and ecosystem filter retained; rendered day advances from 8 to 9 |
| Authentication | Feed, unknown and empty tokens show error and hide all fleet fields |
| Empty state and decimals | Zero rows and exact decimal summary values |
| Runtime assets | Same-origin requests only; no page errors |

The coordinator inspected the saved 1440-pixel desktop and 390-pixel mobile screenshots: readable lowercase badges, distinct state colors and no clipping. The independent browser also checked mobile width. Auth and empty screenshots are retained. These checks do not constitute a complete assistive-technology audit.

## Full specification and evidence reuse

The complete baseline requirement matrix remains in `../stage2-review/requirements-matrix.md`. The full-spec D3 ACCEPT for service `8c9363e0e3201ac95c2a88d45fd08c066f1f0710`, committed in `7cc97be16240175ba277789a18f7987f0574c6f7`, supplies unchanged API, four ecosystem grammar/order/identity/text, ACL/precedence, scans/exposures/deadlines/risk, semantic shared-slot planning/underfill, yanks/freezes, durable retries, genuine Stage 1 takeover, concurrency, corruption rollback and transfer/restart evidence. That review measured the original 8,468,428-byte actual export importing in 5.4422 seconds and a fresh container in 5.5432 seconds, checked all 4,080 original responses and 13 re-signed semantic corruptions. Those paths are byte-unchanged by D4 and their valid results are reused without rerunning them.

The earlier browser evidence supplies unchanged first-50 ordering, five ecosystem options, huge integer display, keyboard labels, initial hiding and network-error behavior. D4 adds the missing rendered-text assertion, current desktop/mobile visuals, exact visible state precedence, auth/empty/refresh and API comparisons. The combined matrix covers the supplied Stage 1 and Stage 2 requirements with the limitations recorded in the earlier reports.

## Preserved failure and verifier gap

The first official isolated cumulative run at `7cc97be16240175ba277789a18f7987f0574c6f7` passed Stage 1 8/8 and Stage 2 11/12. It observed visible `Open` instead of the required `open`. Its report and Stage 2 log are copied into `evidence/prior-official/`; the entire original directory `official-stage2-8c9363e0-20261218-final` remains intact. A harness claimed-stage threshold was not treated as a full pass. Earlier DOM-only text assertions missed CSS capitalization; that gap is documented rather than rewritten as a pass. The original D3 timeout and verifier-fixture failures also remain preserved in their original commits.

## Commands and scope

The reviewer ran `driver.py --phase build`, `--phase browser`, and `--phase stop`, each with the raw output directory above. The coordinator ran `collect_evidence.py --source <raw-directory>`, audited saved results/source and inspected screenshots, then wrote this final report under the owner's continuation. No passing API/transfer suite was repeated and no production code was changed during finalization.

Decision: **ACCEPT the corrected service on the combined independent evidence**. The official cumulative isolated Stage 2 rerun and final freeze are still separate coordinator actions. This is supervised development, not an autonomous-scored eligibility claim. Stage 3/4 material has not been opened.
