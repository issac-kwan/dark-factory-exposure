# Exposure — supervised sequential delivery through Stage 4

## Scope and boundary
Stage 2 is now final and frozen at tree `bb1d9952ea41cacaaf57801a49702cd172503066`, repository `2646ad1caa175396a94b41cb465b02822c9d5b81`, production `957e705789d3d3dc850c85ff7bfd3eec0bb051cf`. Official cumulative isolated checks passed Stage 1 8/8 and Stage 2 12/12 on 18 December. D3 transfer and D4 rendered-casing corrections, independent evidence and prior failures are retained in `STAGE-2-RESULT.md`. The historical Stage 2 design below records how that stage was built; the next authorized step is reading Stage 3 and extending a copy only. Never edit either frozen predecessor folder.

Complete Stages 2, 3 and 4 sequentially under the owner's 18 December continuation. Stage 1 is permanently frozen: Git tree `932512dce85c50be7020f46356601fa6049935f9`; service source revision `6982ebe518b759969a6953f96fdc97179ac4d281`. Keep the same three seats, models and individual runtime approvals. Do not push, publish or upload external evidence. This is supervised development; do not claim autonomous-scored eligibility.

The prior stop-after-initial-review boundary is superseded. Reuse valid unchanged checks and correct confirmed defects with focused independent rechecks. Stage 2 implementation `d3277cd032b7e60135499e2b8c2662e3081740cc` was independently rejected for D3: an actual maximum-volume 180-day export import exceeded 15 seconds against a 10-second limit. Verification commit `335754921e5c0e1425c61c5fcef73327be4acfe4` preserves the failure and passing API/browser/migration/recovery/concentrated evidence. Profile and fix transfer performance without weakening validation or retry preservation; then run the official cumulative Stage 2 isolated harness and freeze Stage 2.

Only after Stage 2 is final and frozen, open `stage-3.md`, copy Stage 2 to `stage-3/`, and implement its full requirements. Only after Stage 3 is final and frozen, open `stage-4.md` and extend a copy in `stage-4/`. Each stage needs a complete offline image, Dockerfile/RUN.md, cumulative API/browser/concurrency/restart/transfer checks, a full-spec independent exact-SHA verdict and the official isolated harness claiming that stage. Add each stage's design and acceptance matrix only when its spec is authorized to be opened. Preserve failures and attributable commits. Use small reproducible loss comparisons with separate evaluation seeds where permitted; avoid speculative optimization.

After Stage 4, run the final isolated all-stage checks and offline eligibility check. Produce actual seat-only usage and per-role deltas, complete FACTORY/mandates/README/results documentation, obtain a genuine full room export if available, and create the required presentation/demo video from real evidence. Record external, login, export and eligibility blockers honestly and finish unaffected work. No destructive cleanup or model/approval expansion.

## Smallest compliant design
### Stage 3 — dependencies and reading the past

Stage 2 is final before this section was written. Read the full cumulative Stage 1, 2 and 3 specifications; Stage 4 remains unopened. Implementer owns only a copy in `stage-3/`; reviewer prepares independent scratch oracles concurrently, then owns only copied verification artifacts after exact-SHA transfer. Frozen predecessor trees must match throughout. Keep one repository writer and one explicitly assigned heavy-check owner.

Extend release records with validated same-ecosystem requirements while retaining original version/range spelling. Resolve installed release requirements by semantic version identity. Compute `via` from the directed graph of packages actually installed: incoming edges determine roots, reachability uses visited sets for cycles, and missing or incompatible dependencies do not erase declared edges between installed packages.

Plan complete simultaneous bundles. Candidate domains include the installed version and newer released unyanked versions; only currently installed packages can change. Enforce every requirement whose source or target is upgraded against the final deployment assignment. A dependency missing from the deployment makes a proposed requiring upgrade invalid. Use constraint propagation and deterministic backtracking/memoization where needed to find a legal closure bundle, including cycles and incoming dependents; do not substitute single-upgrade greediness or an arbitrary search cutoff for mandatory filling. Charge semantic shared slots against the entire existing plan, retain at most one upgrade per pair, and check for further legal bundles while under budget. Prioritize correctness and representative upper-bound timing over speculative optimizer work.

Store deployment changes and exposure opening/closing intervals or equivalent compact indexed histories. Historical reads must reflect all accepted requests through the end of the requested day, using then-current versions, graph/via, criticality, windows, exploitation and overdue weights. Do not replay the full journal for every historical read or copy the complete exposure fleet for every plan. Preserve same-day final state, failed-request non-effects and immutable deadlines. Import actual frozen Stage 2 exports without rewriting completed retries; migration establishes the earliest permitted historical day at that export's highest accepted day. Continue new history from that boundary; export/import and crash replay retain it.

| Stage 3 requirement | Acceptance evidence | Owner |
|---|---|---|
| Requires validation/default/output and identity | Missing/default/10-limit, nested unknown fields, self/duplicate/unknown package and ecosystem-specific semantic ranges/text | Implementer / reviewer |
| Via roots/reachability | Independent graph oracle for chains, diamonds, multiple roots, cycles, disconnected cycles, incompatible ranges and cross-ecosystem same names | Reviewer |
| Simultaneous plans | Brute-force small-fleet bundle oracle; outgoing/incoming constraints, unavailable packages, cycles, yanks/freezes/windows, shared-slot credit and mandatory filling | Reviewer |
| Historical reads | End-of-day event fold independent of service; scans, continuous/reopened exposure deadlines, version/via, exploit, criticality/windows, filters/pagination and validation order | Reviewer |
| Stage 2 takeover | Actual frozen old-service export with successful/refused/rotated retries; exact old responses, no requirements, ecosystem retained, historical floor and continuation through transfer/restart | Reviewer |
| Cumulative image/browser/runtime | Clean exact-SHA offline 2 CPU/3 GiB image, meaningful concurrency/crash/transfer and representative volume; rendered dashboard text/API values and states; reuse demonstrably unchanged evidence | Reviewer |
| Final decision | Full-spec explicit exact-SHA verdict plus official cumulative isolated Stage 3 harness, preserved failures/attributable commits before freeze | Coordinator |

Each directed handoff pastes the complete task/design/acceptance matrix and all three current full specifications in numbered addressed messages. Scope and design ambiguities are resolved inside the three-seat team. After focused corrections, independently recheck affected paths and retain valid unchanged checks. No Stage 4 reading until Stage 3 is final and frozen.

### Historical Stage 2 design
- Keep the single-process threaded HTTP adapter, serialized durable SQLite journal and exact integer calculations. Copy first; extend only the copy. Isolate ecosystem parsing/comparison in a small module, with semantic identity separate from original version text. Internal package keys are (ecosystem, name).
- Extend plan eligibility for yanks/freezes and count canonical non-plain package/target groups as shared slots; plain upgrades count individually. Reuse indexed range/eligibility work where useful and use a deterministic greedy policy. No new optimizer research: legality and mandatory filling take priority while fewer than the requested slots are used. Free joins after the full budget is consumed are optional policy quality.
- Preserve legacy Stage 1 import/replay separately from new response formatting. Upgrade legacy state into plain while retaining completed legacy status/body/path/key responses exactly. Never validate old responses by rewriting them to Stage 2 shapes.
- Serve bundled HTML/CSS/JavaScript from the same image at /dashboard. Choose an accessible navy/ivory operations layout with responsive summary tiles and an exposure table/list. No external fonts/assets/runtime dependencies. Use required test IDs, keyboard labels/focus, explicit loading/empty/error states and safe DOM text rendering. Retain exact decimal values in display; auth failure clears all previously shown fleet data.

## Ownership and sequence
1. Coordinator owns this plan/matrix, full-context handoffs, usage measurement, final official harness and result report. All three configured seats verified present before assignment.
2. Implementer exclusively owns repository mutations/commits in stage-2 service, dashboard, Dockerfile, RUN.md and focused developer tests initially. Record design/bottlenecks, check a representative upper-bound fixture early, then deliver full attributable SHA and complete handoff. Leave stage-1 and root documents untouched. No heavy Docker checks before slot grant.
3. Reviewer concurrently prepares independent version/identity, planner, legacy-transfer and browser/API checks in private scratch. After the implementation handoff, reviewer exclusively owns stage-2/verification and heavy Docker/browser checks. Test exact clean archived revision with 2 CPU/3 GiB and internal/no-outbound network; record image/provenance and screenshot/DOM evidence. Do not fix production code during review.
4. Reviewer sends a full-spec exact-SHA verdict to implementer/coordinator and releases slots. Confirmed defects receive a focused implementer correction followed by independent affected checks, retaining valid unchanged evidence. Coordinator independently audits and runs the official cumulative isolated check before freezing each stage. Repository writes and heavy checks have one explicitly named owner at a time. No redundant full-suite reruns without a change/failure.

## Requirement / acceptance matrix
| Area | Required behavior | Acceptance evidence | Owner |
|---|---|---|---|
| Cumulative Stage 1 | Auth/precedence, scans-only state, immutable deadlines, exact risk/time, durable retries and atomic transfer retained | Focused regressions plus official cumulative API suites; frozen Stage 1 tree unchanged | Implementer / reviewer / coordinator |
| Ecosystem identity | Default plain; validate four ecosystem names; separate same-named packages; ecosystem in every package-bearing new record and sorted scans/filter | Cross-ecosystem collision and output/query checks | Implementer / reviewer |
| Version grammar/order | <=64 chars; strict plain; wren numeric prerelease NEWER than alphanumeric; ignored build metadata; heron epochs/zero padding/suffixes; crane run order/leading zero identity | Independent comparison tables/oracle, invalid boundaries and semantic duplicate/unknown-release tests | Implementer / reviewer |
| Text preservation | Semantic identity controls all rules while release, scan, range and selected release text are retained | Equivalent spelling release/scan/yank/plan/response fixtures | Implementer / reviewer |
| Shared-slot planning | Plain per upgrade; other ecosystems per semantic package/target group; at most one pair; mandatory filling while slot usage is below budget, incl. zero/negative benefit; full-budget free joins optional | Independent slot/eligibility/underfill oracle; concentration/per-request observations | Implementer / reviewer |
| Yanks | Feed-only keyed operation, semantic released identity, echo original release spelling, already_yanked; scans may report yanked, plans may not choose them | Precedence, retry, planning and persistence checks | Implementer / reviewer |
| Freezes | Team-own/ops keyed operation; inclusive from/until and from>=day; foreign deployment404; frozen plans excluded | ACL, boundary, overlap, retry and concurrency fixtures | Implementer / reviewer |
| Legacy migration | Actual Stage 1 export imported as plain, highest day/identity/history preserved; original completed responses byte-equivalent in JSON shape/status | Import actual old-service export containing successes/refusals and rotated keys; continue quarter, restart/export/import | Reviewer |
| Runtime | Single offline image, PORT, 60s readiness, 50 in flight, 1s ordinary /10s import-reset, crash-durable acknowledged responses | Exact-image build, sampled upper-bound timing, SIGKILL/restart, concurrency and state corruption checks | Reviewer |
| Dashboard DOM | Required test IDs/values; first50 API exposures in order; five ecosystem options; state precedence exploited>overdue>open; decimal fields | Independent real-browser DOM/API comparisons, >50 rows/filter/refresh retention | Reviewer |
| Dashboard states/visual | Initial hidden fleet; valid open; invalid/non-ops auth hides fleet; empty dataset; refresh/error; polished accessible responsive offline page | Browser screenshots at desktop/mobile, keyboard/labels, request origin log, auth/error/no-data screenshots/assertions | Reviewer |
| Cycle evidence | Attributable implementation SHA, independent exact-SHA verdict, official cumulative isolated result if runnable, measured seat usage, known limits | Local report and preserved outputs; no external publication or invented eligibility | Coordinator |

## Exact paths
Repository: /Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/result

Official package: /Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/starfield-buildathon-2026

Read only current requirements: challenges/exposure/spec/stage-1.md and challenges/exposure/spec/stage-2.md under the official package. Participant guide: docs/participant-guide.md. Future efficiency supplements: setup/efficiency/factory-{coordinator,implementer,reviewer}.md under this repository.

Harness: /Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/scripts/harness.sh

Outputs: /Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/<new-unique-stage2-directory>

Final command: `harness.sh run --track exposure --repo <absolute-repo> --stage 2 --mode isolated --out <new-unique-check-folder>`. Automatic next-stage probes do not authorize reading later-stage materials.

Existing genuine Stage 1 export fixture: /Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/reviewer-6982ebe-20261216-1633/default/export.json. Reviewer verifies provenance/content and adds a fresh frozen Stage 1 HTTP export if needed for completed-response coverage.
