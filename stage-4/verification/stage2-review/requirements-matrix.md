# Independent Stage2 requirements / verification matrix

Authoritative sources: current supplied Stage1 and Stage2 specifications, read17Dec2026. Coordinator plan/matrix supplies cycle and ownership constraints. No Stage3/4 material or existing domain-product source used. Stage1 frozen tree932512dce85c50be7020f46356601fa6049935f9 is read-only. Executed on exact d3277cd032b7e60135499e2b8c2662e3081740cc. Independent image/API/browser/migration/recovery evidence is under evidence/. Final verdict: REJECT for distributed180-day import exceeding10s; passing rows are bounded observations, not proof of all possible interleavings.

| Requirement | Independent evidence/check | Status |
|---|---|---|
| Cumulative strict auth/ACL/error shape and validation precedence | Plain regression plus yanks/freezes role/path/body/key/time/state combinations | PASS: API/browser/source audit |
| Cumulative scan-only software state, replacement and immutable exposure deadlines | Plans/changes/feeds leave packages unchanged; affected scan continuity and reopen | PASS: API/browser/source audit |
| Cumulative exact nonnegative days/highest accepted day/risk | Severity/deadline boundaries, failed future mutation, huge day integer, exploited/overdue/current-criticality | PASS: API/browser/source audit |
| Cumulative caller-scoped durable retries/refusals/rotation | Same/different key/body/path, earlier success/refusal after new state/day/token, concurrent retries and restart | PASS: API/browser/source audit |
| Cumulative strict reset/import rollback and full state transfer | Invalid nested document, semantic tampering, round-trip before/after restart | PASS: API/browser/source audit |
| Four ecosystem names and omitted defaults | Release/advisory/scan omitted plain; reject null/empty/wrong type/unknown/case | PASS: API/browser/source audit |
| Identity=(ecosystem,name), not name alone | Same name in all4, concurrent installs, independent advisory/range/yank effects | PASS: API/browser/source audit |
| Ecosystem field in all new package-bearing records | Release/advisory/scan/exposure/upgrade shape assertions | PASS: API/browser/source audit |
| Packages sorted by ecosystem then name | Deliberately reversed scan input; same-name cross ecosystem | PASS: API/browser/source audit |
| Exposure ecosystem filter validation/order/pagination | Each value, invalid value and default list; browser first50 comparisons | PASS: API/browser/source audit |
| Version text <=64 chars in all contexts | Exactly64 accepted wren metadata and65 rejected; source audit release/range/scan/yank paths | PASS: API/browser/source audit |
| Plain exact3 components,9digit/no-leading-zero | Valid numeric maximum; bad component counts/sign/zeros/characters | PASS: API/browser/source audit |
| Wren prerelease/core/metadata syntax | Numeric prerelease0/9digits vs leading zero/10digits; metadata may be numeric with leading zeros | PASS: API/browser/source audit |
| Wren NONSTANDARD numeric-newer-than-alpha | Adjacent release/range/scan/plan observations through API; table/order oracle | PASS: oracle549 + API version_orders |
| Wren no-prerelease newer; prefix/alpha order; metadata ignored | A/Z/a/z and prefix pairs; equivalent metadata spellings | PASS: API/browser/source audit |
| Heron epoch/release1..5 components/padded zeros | Epoch domination;0! equivalence; unequal5th component; malformed6th | PASS: API/browser/source audit |
| Heron suffix .dev<a<b<rc<none<.post and numeric suffix order | Explicit order chain and invalid compound suffix/case/zeros | PASS: API/browser/source audit |
| Crane epoch/upstream/revision grammar | Starts digit, allowed chars, per-digit-run9limit, revision optional0 | PASS: API/browser/source audit |
| Crane run order ~<end<letters<.<+, letters lexical and digits numeric | Adjacent strings, tildes/end/zero runs, revision ordering | PASS: API/browser/source audit |
| Semantic identity for every released-version rule | Duplicate equivalent release, equivalent scan known, semantic yank, no equal-version upgrades | PASS: API/browser/source audit |
| Original text retained by releases/ranges/scans/exposures/plans/yanks | Release vs equivalent scan spelling; published ranges exact; chosen upgrade release spelling | PASS: API/browser/source audit |
| Shared slots for nonplain semantic package/target, plain individual | Explicit same/different ecosystem/name/target groups; independent comparator grouping | PASS: API/browser/source audit |
| At most one upgrade per deployment/package and slots bound | Oracle over24 seeded mixed fleets, differing current versions/yanks/freezes | PASS: API/browser/source audit |
| Mandatory filling when used slots<budget | Enumerate every remaining legal newer unyanked exposure-closing target, including zero/negative benefit | PASS: API/browser/source audit |
| Free join with full used-slot budget | Team resolved literal rule4: only underfilled slot count triggers mandatory filling; omitted full-budget free join is policy quality. Shared groups use semantic target identity | PASS: resolved literal rule4 +24-fleet oracle |
| Plans window/freeze/current-package/newer/available release | Independent property oracle; current snapshot before/after plans | PASS: API/browser/source audit |
| Yanks feed-only, valid key, response old release spelling | Role/precedence/replay/semantic duplicate/unknown tests | PASS: API/browser/source audit |
| Yanked target excluded from all subsequent plans; scans allowed | Yank target then later plans empty or legal alternative; scan yank succeeds | PASS: API/browser/source audit |
| Freezes own-team/ops, foreign/missing404 | All roles and ownership, body validation vs state resolution order | PASS: API/browser/source audit |
| Freeze day<=from<=until inclusive | from/until equal, inside/atend/dayafter, overlapping freezes; existing scan/window unchanged | PASS: API/browser/source audit |
| Freeze/yank retries and persistence |50 identical-key concurrent calls, exact status/body across restart/import/token rotation | PASS: API/browser/source audit |
| ACTUAL Stage1-produced export accepted | Provenance-checked6982ebe5 export; SHA256 e2e625746474a4bccfd3ee6edf1f18ceaba705806a202795b62a995022beefc5 | FIXTURE VERIFIED |
| Migration preserves plain identity/current exposures/day/plans/history | Compare new GET shapes to known old state, original old completed responses retain exact legacy shape/status | PASS: API/browser/source audit |
| Migration includes refused and rotated-token retries | Genuine12-record frozen Stage1 HTTP export, SHA2565b8c4c69f49157f2feac18bcfc536f17d44dbfd03fc79a5ed5fac86fafba488b; includes403/404/409 andfeed/scanner/team rotations; independent replays andold-state fold | PASS: migration andindependent state oracle |
| Migration continues quarter and survives export/import/restart | New ecosystem work after old highest day, old original keys replay before/after round-trip | PASS: API/browser/source audit |
| Self-contained Docker/RUN/PORT and offline runtime | Exact archived commit,2CPU/3GiB/internal network, no outbound, inspected provenance | PASS: exact constrained image/recovery; see runtime exception below |
| Readiness60s, ordinary1s/import-reset10s and50 in flight | Startup4.182s;50-way reads/races pass; distributed ordinary max0.7242s;180-day genuine export import times out15.1111s | FAIL: import10s limit |
| Crash-durable acknowledged results | Own container SIGKILL; compare snapshots/retry successes/refusals/new state | PASS: exact constrained image/recovery; see runtime exception below |
| /dashboard public200 and entirely same-origin assets | Chromium request log+offline internal network; no external assets/fonts | PASS: API/browser/source audit |
| Required dashboard token/open/refresh/error testids | Real visible elements, validops and invalid/missing/non-ops behavior | PASS: API/browser/source audit |
| Initial fleet invisible and no fleet with auth error | Check visible summary/exposure-prefixed nodes beforeopen and after prior successful load fails | PASS: API/browser/source audit |
| Five exact summary decimal fields | API comparison, no commas/exponent, huge accepted day>2^53 exact display | PASS: API/browser/source audit |
| Ecosystem select exactly5 values and re-filtering | All4+empty; API filtered rows after each selection | PASS: API/browser/source audit |
| Exposure children exactlyfirst50 ordered rows |80-row fixture, API first50 ids/values; no extra row wrappers counted | PASS: API/browser/source audit |
| Row package/version/fix_by/state and exploited precedence | Deliberate open/overdue/exploited+overdue fixture; exact API-to-DOM assertions | PASS: API/browser/source audit |
| Refresh retains token and filter, updates day/data | Advance service day using API then real refresh click | PASS: API/browser/source audit |
| Empty/network/error/loading/keyboard/accessibility/visual | Desktop/mobile screenshots, no page overflow, labels/tab focus, injected network failure and recovery | PASS: API/browser/source audit |
| One complete exact-SHA review, preserve failures, reviewer never fixes production | Complete results despite fixture failure; oneREJECT;18Dec owner continuation permits separately coordinated focused corrections after release | PROCESS CONSTRAINT |

## Practical limits and pending execution

Version oracle uses no service comparator. Planner oracle checks required invariants rather than optional ranking. Genuine legacy export provenance was audited from frozen-service capture code/tree/hash; reviewer reused this genuine fixture and independently replayed all records and folded old accepted events. No duplicate old service was generated. Browser screenshots were visually inspected at desktop1440/mobile390; original auth/network screenshots were after successful recovery, supplemented by visible-error captures. Data/key namespaces are isolated; phases ran serially.

Distributed fixture:20 teams/300 deployments/100 packages/3000 releases/600 advisories/30 packages per deployment,180000 open exposures,180 saved daily plans. Concentrated fixture:3000 wren releases/600 advisories/300 distinct installed versions/180000 exposures. Both are permitted. Ordinary requests remained below1s in these runs; distributed import exceeded10s. The report does not claim every workload meets limits.

Full50-way concurrency is sampled, not all interleavings. Hardware power loss is not simulated. Container CPU/memory are enforced; stats are samples rather than peak resident measurements. Browser accessibility checks cover labels/focus and visible layout, not a complete assistive-technology audit. No minimum planner loss is required or claimed. Coordinator owns the separate official cumulative isolated run and usage reporting. Stage1 frozen tree remained unchanged; Stage3/4 material is unopened by reviewer.
