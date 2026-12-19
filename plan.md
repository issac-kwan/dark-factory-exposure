> Owner update: the current Stage 4 work may be pushed as an unaccepted checkpoint.
> This supersedes the push gate only; review, verification and freeze gates remain.

> Update, 19 December 2026: Stage 4 implementation and local application checks
> are complete in the working tree. Official/container/browser acceptance and
> independent review are blocked or outstanding; no Stage 4 freeze or push has
> occurred. See [STAGE-4-RESULT.md](STAGE-4-RESULT.md). The release gates below remain
> in force.

# Exposure — Stage 4 delivery and final evidence

## Current authority and frozen predecessors

On 18 December the owner explicitly accepted the official cumulative Stage 3 harness as the progression gate and authorized opening Stage 4, implementation, independent checks, the official cumulative Stage 4 harness and a push after those gates. This supersedes the earlier no-push boundary and the requirement to wait for a complete independent Stage 3 acceptance before proceeding. It does not create that missing acceptance.

The verified isolated report at checks/official-stage3-02c21d3-final/report.json records revision 02c21d3bd0c473ae74b1c62c8a40b63ef7ab18c1, Stage 1 8/8, Stage 2 12/12, Stage 3 6/6, highest_contiguous 3 and claimed_stage 3. The owner reports performing the commits/checks and pushing this revision. Local origin/main matches. The report provenance is working-tree, not a clean archived independent review. Independent Stage 3 default-output rejection on 80b2f61, four passing graph cases, 24 bundle cases and 15 historical days remain genuine evidence; the corrected revision's complete independent review was interrupted, and the owner reports a reviewer model error. Preserve this limitation rather than inventing ACCEPT.

All three predecessor folders are now frozen, including existing historical verification. Never edit, stage new files into or commit changes inside them:
- stage-1 tree 932512dce85c50be7020f46356601fa6049935f9.
- stage-2 tree bb1d9952ea41cacaaf57801a49702cd172503066.
- stage-3 tree 6e2d1e002cbcb2aa2d377ec7e0bfb9482b8cd56b, production revision 02c21d3bd0c473ae74b1c62c8a40b63ef7ab18c1.

Retain the untracked Stage 3 reviewer artifacts and external raw results without cleanup or relabeling. Future closure notes belong in root results/documents, outside frozen predecessors. STAGE-2-RESULT.md retains the D3 import timeout and D4 official 11/12 rendered-case failure, their corrections and final official 12/12 result. STAGE-3-RESULT.md records the distinct official pass and independent limitation.

## Scope, owners and gates

Build Stage 4 for the operations/team HTTP service and its existing offline dashboard. All four authoritative specifications apply, with later explicit changes overriding earlier rules. Keep the same coordinator, implementer and reviewer seats, models and individual runtime approvals. No extra agents, official test changes, seed special-casing, speculative optimizer research or destructive cleanup. This is supervised work; do not claim autonomous scored eligibility.

Coordinator first publishes this plan and records the Stage 3 freeze, then releases the repository writer to the implementer. Implementer alone owns stage-4 production, dashboard, Dockerfile, RUN.md and focused developer tests. Copy the committed frozen Stage 3 folder from its exact revision, preserving inherited verification as history; do not copy the untracked unfinished Stage 3 probes as new acceptance. Reviewer concurrently owns only private scratch/read-only preparation. No resource-heavy checks run until coordinator explicitly grants that slot; any old reviewer container must be captured/stopped only by its owner.

Implementer delivers checked full committed SHA, exact development commands/results/failures/limits, predecessor tree checks, architecture/resource notes and a complete directly pasted task/design/all-four-spec handoff, then releases the writer. Coordinator verifies the committed tree and transfers only stage-4/verification/stage4-review plus the heavy slot to the reviewer. Production freezes during review.

Reviewer tests a clean archived exact revision and supplies an explicit full-spec ACCEPT or REJECT with a matrix distinguishing executed, source-audited reused and unverified evidence, reproducible defects, raw outputs, image provenance, timings, memory and inspected screenshots. Reviewer never fixes production. Confirmed failures receive focused implementer corrections and affected independent rechecks while retaining valid unchanged evidence. Full acceptance cannot follow only a developer suite, inherited verdict or official sample pass.

After reviewer evidence and slot release, coordinator audits the verdict and runs the official cumulative Stage 4 isolated harness. Resolve any failure before freeze. Then run required final all-stage/offline eligibility checks, preserve results and attributable commits, and push the verified branch normally to the existing intended remote (no force push). Owner authorization covers this gated push; it does not authorize unrelated external uploads or publication. Record external/authentication blockers precisely and finish unaffected work.

## Smallest compliant design

Copy Stage 3 and retain isolated prior-format replay modules so completed legacy response bodies remain exact. Extend routing/validation/state only in Stage 4; new advisory records always expose amended_day and withdrawn_day, and every new exposure view exposes accepted_until. New release responses continue to expose requires by default. Imported old completed responses remain unchanged.

Represent accepted mutations with a stable arrival sequence and the highest accepted day at arrival, separately from their effective day. Effective-time ordering is (request day, accepted order for equal days). A late scan is inserted into that ordering, not appended as if it happened now. Preserve multiple same-day moments, including close/reopen transitions. A plan never changes a deployment's installed packages, including when its proposed upgrade later fails.

Maintain indexed per-deployment scan/change timelines, advisory revision/withdrawal timelines and exposure intervals or equivalent compact derived state. Recompute only affected deployment/advisory timelines after late scans or feed revisions and invalidate affected cached views. Do not replay the entire durable journal on every read or store a full fleet snapshot per request. Use the 14-day late horizon and existing indexes where helpful, but implement correctness before additional optimization. Check a representative upper-bound fixture early.

Historical reads without known use all information received now, ordered by effective moments through as_of. With known, select the accepted request prefix ending before the first accepted request whose day exceeds known, then evaluate as_of in that prefix. Late requests received after that cutoff remain excluded even when their own day is earlier. Store enough arrival/watermark information to reproduce this distinction through transfer and crash recovery. For exploitation, first select flags visible in that prefix, then use their since/exploited_day when calculating historical weights.

Advisory amendments affect ranges/severity from their effective moment; withdrawal permanently removes coverage. Rebuild affected exposure opening/closing moments, while fix_by is now opened_day plus the severity interval for the day read. Earlier Stage 3 immutable-deadline behavior is explicitly replaced by this rule. An exploitation since cannot precede publication and defaults to the flag day.

Risk acceptances are inclusive intervals keyed by deployment and advisory. For a day read, accepted_until is the maximum until among intervals covering that day. Acceptance does not close the exposure or remove it from open/exploited counts; it sets overdue false and risk weight zero. Intervals apply by identity, including later reopening. Only unaccepted open exposures drive mandatory plan filling; dependency legality, incoming constraints, shared slots, yanks/freezes/windows and one upgrade per pair remain intact. Do not suppress a legal dependency upgrade merely because that package also has accepted risk.

Preserve existing as_of history floors. A genuine Stage 3 takeover additionally establishes the stated late-scan lower bound and known floor at its highest recorded day; keep these bounds distinct from each other and from ordinary day validation. Preserve original Stage 3 history where available rather than discarding valid earlier as_of data. Import through isolated Stage 3 semantics, retain exact completed successes/refusals/rotated-caller retries, normalize new read records, and continue Stage 4 history durably. Validate signed and re-signed semantic corruption atomically.

## Acceptance matrix

| Area | Required checks | Owner |
|---|---|---|
| Advisory revisions | Feed ACL/path/body/key/stale/state precedence; ranges-only/severity-only/both; nested strictness; defaults amended_day/withdrawn_day; repeated keys; withdrawn blocks amendment/withdrawal/flag but retries remain exact | Implementer / reviewer |
| Late exploitation | Optional since default, integer/type/bounds, before_publication, already flagged/withdrawn precedence, historical exploited/risk before and after knowledge cutoff, durable retry | Reviewer |
| Moment-based exposures | Independent event fold of publication/amendment/withdrawal and scans; same-day accepted order; disappearing/reopened/continuous exposures; severity-driven fix_by on day read; failed requests have no effect | Reviewer |
| Late scans | Exactly highday-14 allowed, -15 stale, normal non-scan stale rule retained; earlier scan changes only until later scan; equal-day scan order; highest last_scan_day; high watermark never decreases; genuine migration scan floor | Reviewer |
| Known/as_of | known only with as_of, as_of<=known<=highday, validation after as_of and previous limit/after order; first-greater-day prefix including late arrivals; default knowledge-now differs when appropriate; filters/pagination/ACL/empty/high-day gaps; no unsolicited known on deployment endpoint | Reviewer |
| Accepted risk | Own/team/ops permissions and foreign404; unknown/nonexposed advisory409; until>=day; inclusive overlap/max-until; accepted_until always present; overdue false/risk0 but exposure counts retained; historical knowledge and reopened identity | Reviewer |
| Plans and failures | Brute-force small-fleet bundle oracle with accepted-only underfill allowed, accepted+unaccepted mix, incoming/outgoing constraints/cycles/shared semantic slots/windows/freezes/yanks; plans never install packages and scans alone reflect successful changes | Reviewer |
| Legacy takeover | Actual frozen Stage 3 HTTP export with successes/refusals/rotated tokens; exact old status/body; old advisory/exposure normalization only for new reads; all historical/scan/known floors, new writes after import, continuation and reexport/import/restart | Reviewer |
| Cumulative contracts | All four ecosystems/version identity/original text, requires defaults/via, graph/bundles, auth/ACL/error precedence, strict schemas, retries/refusals/rotation, crash durability and atomic corrupt import rollback | Implementer / reviewer |
| Runtime | Clean archived exact-image 2CPU/3GiB, internal/no-outbound, nondefault PORT, readiness60s, ordinary1s/import-reset10s, 50 in flight, 20teams/300deployments/100packages/3000releases/600advisories/30installed/180days; measure amendment fanout, late-scan rebuild, known history, planner and transfer/replay | Reviewer |
| Browser | Real Chromium rendered lowercase states and precedence with accepted overdue suppression, API decimal/row/order/filter/first50/refresh retention, auth clear/initial hidden/empty/error, desktop/mobile screenshot inspection and same-origin log; no new UI control is required by Stage 4 | Reviewer |
| Release evidence | Full implementation SHA, independent full-spec verdict and evidence commit, official cumulative Stage4 isolated/all-stage checks, unchanged predecessor trees, normal authorized push; no fabricated Stage3 acceptance | Coordinator |

Resolve routine semantic questions inside the three-seat team with the full supplied requirements and distinguishing fixtures. Additional architecture is optional only if a measured bottleneck requires it. Use small reproducible quarter-loss comparisons with separate evaluation seeds where permitted; record limits rather than overclaim improvement.

## Paths and commands

Repository: /Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/result
Official package: /Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/starfield-buildathon-2026
Authoritative specs: challenges/exposure/spec/stage-1.md through stage-4.md under that package.
Frozen source: repository stage-3 at 02c21d3bd0c473ae74b1c62c8a40b63ef7ab18c1.
Implementation target: repository stage-4/.
Reviewer target after transfer: repository stage-4/verification/stage4-review/.
Unique raw outputs: /Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/<new-unique-stage4-directory>.
Harness: /Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/scripts/harness.sh

Official command after independent verdict/release:
`harness.sh run --track exposure --repo <absolute-repo> --stage 4 --mode isolated --out <new-unique-output>`.

Every substantive handoff pastes the complete current task/paths/ownership/artifacts/acceptance, this current design/matrix and all four full current specifications in numbered addressed messages. Paths are convenience, not replacement content.

## Final evidence still required

After the verified Stage 4 release, finish FACTORY/mandates/README/results, actual seat-only usage and per-role deltas, genuine room export if available, the required presentation and demo video from real room/evidence. Exclude human/supervisory/automatic approval-review sessions from seat totals; record restart/session-attribution gaps honestly. Preserve all failures, model/runtime recovery, owner interventions and genuine authorship. A slideshow alone is not a video of the actual workflow. Record any login/export/eligibility limitations and complete unaffected deliverables.
