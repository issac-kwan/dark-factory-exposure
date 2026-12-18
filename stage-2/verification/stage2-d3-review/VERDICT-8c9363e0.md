# ACCEPT — Stage 2 independent full-spec correction review

Reviewed service/full SHA: **8c9363e0e3201ac95c2a88d45fd08c066f1f0710**.

**ACCEPT. D3 is resolved in the independent constrained-image recheck.** The original actual180-day export imports204 in5.4422s HTTP; a fresh container imports it in5.5432s, both below10s. All4080 original response statuses/bodies, current deployment state,180 saved plans and exact export agree. The full-spec decision combines the affected checks below with the audited unchanged baseline evidence. Coordinator's official cumulative isolated harness and final freeze remain separate requirements.

## Revision, change and provenance

Only production delta since the baseline is domain.py eligibility iteration and the saved-plan underfill call: use the existing package advisory index, intersect with actual open exposures, and exclude exact selected deployment/package pairs before grouping. No persistent cache or validation bypass was added. See `source-audit.md` for the eligibility argument and evidence reuse boundaries. service.py, versions.py, legacy_domain.py, Dockerfile, dashboard and Stage1 are unchanged. Frozen Stage1 tree remains `932512dce85c50be7020f46356601fa6049935f9`.

Clean `git archive` of the full reviewed SHA built image `sha256:f491822d11eaa8a3d2b30cca1454ca643312c23b997d945e1395c8a3b5aea6b4`. Runtime:2CPU/3GiB, nondefault PORT18123, internal Docker network. Readiness1.1558s; outbound probe failed errno101. Inspects/build commands are preserved. Memory samples94.59MiB after the large transfer and11.5MiB after small legacy replay; these are snapshots, not peak resident measurements.

Original D3 fixture: `/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/reviewer-stage2-d3277cd0-20261217-1455/distributed/large-export.json`,8468428bytes,SHA256`26cf416029a0d27cada85eaafd84be2406360ff9bd8c6b34f50e81474d8bdee2`. This is the unchanged service-produced export that previously failed, not a regenerated replacement. It contains20teams/300deployments/100packages/3000releases/600advisories/30packages per deployment/180days,180000exposures and180dailyplans.

## New independent execution

| Check | Result |
|---|---|
| Actual export import |204,5.442171939s HTTP;5.717367865s complete client operation including local logging |
| Fresh disk/container import |204,5.543212507s HTTP;6.612840162s client operation including local logging |
| Current state | All300 deployments equal their latest captured scan responses; summaryday179/open180000/overdue180000/exploited0/risk450000000; exact first/final exposure pages and export match |
| Original retries | All4080 accepted statuses/bodies replay exactly despite highestday179; includes180 saved plans; no journal/state changes |
| Large abrupt recovery | SIGKILL recorded own container; healthy5.1698s;180plan retries/sample current state/exact export pass |
| Semantic integrity |13 re-signed corruptions rejected422, each leaving prior export exactly unchanged; five positive source documents import successfully |
| Changed live planning path |24-fleet independent slot/eligibility/mandatory-fill oracle plus sharing/yanks, inclusive freezes and transfer-corruption groups pass |
| Genuine Stage1 takeover | Actual12-record legacy fixture with200/201/403/404/409 and feed/scanner/team rotation replays exactly through continuation, new-format re-export/import and SIGKILL; restart0.6550s |
| Independent legacy state | Accepted-event fold matches actual current-state checkpoint, including plain identity, scan spelling, opened1/fix8, exploitedrisk2700 andday2 |
| HTTP limits |6155new requests; all ordinary requests<1s, max0.368913343s. All imports/resets<10s. See `timing-summary.json` |

The13 corruption cases cover: omitting one eligible pair, omitting all pairs, duplicate pair, equal-current target, newer still-exposed target, unknown release/package/deployment, equivalent but non-original release spelling, yanked/frozen/outside-window upgrades and an upgrade with zero slot budget. Envelope checksums are recomputed, so rejection must retain semantic validation rather than rely on digest mismatch. All source exposures in these fixtures have zero severity, retaining mandatory-fill coverage independent of score.

## Full-spec evidence matrix

The complete requirement-level baseline matrix is `../stage2-review/requirements-matrix.md`, committed at335754921e5c0e1425c61c5fcef73327be4acfe4. Its single runtime import failure is superseded only by this correction review; the historical REJECT remains unmodified. The following mapping covers all supplied specification areas on the current revision.

| Requirement area | Evidence and current disposition |
|---|---|
| Stage1 scope/scans-only software, exact exposure membership, immutable deadlines | Baseline complete source/API audit and cumulative lifecycle tests; new all300scan snapshots/current exposure pages; PASS |
| Delivery/offline/PORT/startup/resource/request limits | New exact image/inspects/startup/no-outbound and6155timings; baseline50-client andmaxvolumeordinary timings; D3 actual transfer nowPASS |
| Days/version/name/range grammar, numeric arithmetic | Baseline strict validation/boundaries/549independent version oracle andactual API comparison; parser unchanged; newrisk450000000/state fold; PASS |
| Caller ACL, token rotation, error shape and first-failure precedence | Unchanged HTTP/routing/token implementation andbaseline12API groups with corrected precedence fixture; newlegacy rotated caller replay; PASS |
| Releases/advisories/exploit and scan/change lifecycle | Baseline publication/range/continuity/criticality/deadline tests; affected package-index publication/legacy audit andnewplanner/transfer tests; PASS |
| Exposure read/filter/order/pagination and summary | Baseline API/browser all ecosystem filtering/order, newcurrent-state first/final pages andexactsummary; PASS |
| Plan legality/window/newer/slot/mandatory filling | New24-fleet independent oracle and13semantic corruption checks, actual180plan exactreplay; baselinezero/negativebenefit properties; PASS. Full-budget free joins remain optional per literal rule4 |
| Idempotency success/refusal/path/body/key/stale/restart | Baseline full precedence/concurrency/refusal/rotation; all4080newretry comparisons andgenuine12legacyresponses across crash/import; PASS |
| Reset/export/import atomicity/durable persistence | Newactual/freshtransfer/restart/corruptionrollback; baselineacknowledged yanks/freezes/rotation3crashchecks; PASS |
| Ecosystem identities/output/sort, semantic version equality and original text | Baselinecomplete4ecosystem API/version/text matrix; unchangedparser/formatters; new4ecosystem corruption andplanner fixtures; PASS |
| Shared slots/yanks/freezes | Newaffectedplanner/sharedgroup/yank/freeze boundary tests andillegal savedplan imports; baselineACL/race/persistence; PASS |
| Stage1 upgrades/migration | Newgenuineoldexport/exacthistoricalshape+status, continuation/roundtrip/crash andindependentstatefold; PASS |
| Dashboard all required DOM/API/auth/filter/refresh/decimal/state behavior | Byte-unchangeddashboard/HTTPassets; baseline realChromium first50of80, all5options, exact31digitday, authclearing/empty/network/keyboard checks; screenshot/DOM evidence reused; PASS |
| Dashboard self-hosted offline/visual/accessibility | Baselineinspecteddesktop1440/mobile390/empty/visibleauthandnetworkerror screenshots, sameoriginrequestlog/nopageerrors; unchangedassets andnewinternalnetwork; PASS |

## Commands and reproducibility

From repository root, each command below ran once with the normal individual runtime approval. Output base:
`/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/reviewer-stage2-d3-8c9363e0-20261218-1130`

```sh
python3 stage-2/verification/stage2-d3-review/driver.py --phase build --out <output-base>
python3 stage-2/verification/stage2-d3-review/driver.py --phase transfer --out <output-base>
python3 stage-2/verification/stage2-d3-review/driver.py --phase focused --out <output-base>
python3 stage-2/verification/stage2-d3-review/driver.py --phase stop --out <output-base>
```

For reproduction use a NEW output base; the driver refuses overwriting phases. Client scripts import no production domain/comparator modules. Source syntax/offline fixture checks ran during preparation; the independent legacy event fold ran against the new HTTP checkpoint. `evidence/` holds compact commands/results/provenance; `evidence/raw-evidence-index.json` records raw paths/bytes/SHA256, including complete HTTP bodies retained outside Git. Baseline real-browser screenshots remain at `../stage2-review/evidence/browser/` and `../stage2-review/evidence/browser-errors/`.

No new service or verifier failures occurred in this focused execution. The original15.1111s D3 timeout and the earlier invalid freeze verifier fixture remain preserved in3357549. The host5.1606s development result was not treated as independent acceptance. No full passing browser/API suite was repeated; only affected groups were rerun.

Limits: representative volumes/timings and sampled concurrency do not enumerate every valid workload/interleaving; no hardware power-loss or complete assistive-technology audit. No optimizer quality/minimum loss or autonomous-scored eligibility claim. Stage1 is untouched and no later-stage material was read. Coordinator still must run the official cumulative isolated Stage2 harness before freezing Stage2.

Both newly recorded reviewer-owned service containers were stopped after evidence capture. Images/disks/network and all failure history remain available locally. Verification writer and heavy slots are released with the attributable evidence commit handoff; no production/root/Stage1 file was edited by reviewer.
