# Independent Exposure Stage 1 verification matrix

Source: supplied `challenges/exposure/spec/stage-1.md`, read 2026-12-16. No later-stage specifications or product sources used. The table below preserves initial planned coverage; prepared checks are not passing evidence. The observed evidence table records the independently executed scope for service revision `9407da89c836207a9ab4e726ab05df656e66645a`. Every requirement was also audited against that revision's complete domain and HTTP/store source. Runtime acceptance is REJECT because concentrated-volume timing exceeds the requirement.

| Requirement | Independent check / audit | Initial status |
|---|---|---|
| §1 Only latest scan changes running packages | Snapshot before/after plans, changes, feeds, retries | UNVERIFIED |
| §1 Exposure iff running package/version intersects any advisory range | Oracle across null, overlapping and disjoint ranges; scan/publication ordering | UNVERIFIED |
| §1 Plans respect day windows, running package, released newer target | Validate every output against independent version/range oracle | UNVERIFIED |
| §1 Slots and uniqueness per deployment/package | Zero/max slots, many advisories per package, 50 concurrent plans | UNVERIFIED |
| §1 No available useful upgrade left when plan underfills | Enumerate remaining deployment/package candidates | UNVERIFIED |
| §1 Fix-by immutable while exposure stays open | Change version within range, criticality, windows, exploit flag | UNVERIFIED |
| §2 Dockerfile and RUN.md self-contained | Clean exact-SHA image build and documented launch | WAITING SLOT |
| §2 PORT respected; no runtime outbound access | Alternate port; isolated runtime network | WAITING SLOT |
| §2 Health in 60 seconds | Measure monotonic startup-to-200 | WAITING SLOT |
| §2 CPU 2, memory 3 GiB | Container resource limits and inspect | WAITING SLOT |
| §2 50 in-flight requests | Threaded same/different key races; read/write mix | PREPARED |
| §2 Maximum declared data scale | 20 teams/300 deployments/100 packages/3000 releases/600 advisories/30 packages/180 days | PREPARED |
| §2 1s request limits; reset/import 10s | Record every HTTP wall time; scale operation distributions | PREPARED |
| §2 All sent responses survive abrupt restart | SIGKILL container after acknowledged success and refusals; compare reads/retries/export | WAITING SLOT |
| §3 Highest accepted day monotonic | Same-day acceptance; stale rejection; failed future request does not advance | PREPARED |
| §3 Exact nonnegative integer days | Reject bool/float/string/negative; very large integer arithmetic | PREPARED |
| §3 Window d mod 7 | Multiple weekdays and large day | PREPARED |
| §3 Version grammar | Leading zero, missing/extra component, suffix, sign, whitespace, 10 digits, newline | PREPARED |
| §3 Numeric component comparison | 1.9.0/1.10.0 and 999999999 component bounds | PREPARED |
| §3 Ranges lower inclusive upper exclusive; introduced < fixed | Boundaries, unbounded ranges, nested extras, invalid endpoint order | PREPARED |
| §3 Package/id grammar, lexical order | Length 1/64/65, punctuation/case, newline; ASCII string order | PREPARED |
| §4 Structured errors | Status, error.code, nonempty string message for each refusal | PREPARED |
| §4 Strict bodies at every object level | Unknown/missing fields, arrays/scalars/null, malformed JSON, duplicate scan package | PREPARED |
| §4 Exact validation precedence | token → role → path ids → body → repeated key → stale → needed state | PREPARED |
| §4 Reset validation and atomic replacement | Invalid nested reset leaves export unchanged; valid reset clears all histories/day | PREPARED |
| §4 Unique ids/tokens, deployment team references | Duplicate teams/deployments/tokens, unknown team, criticality/windows boundaries | PREPARED |
| §5 Access table | Every caller against every endpoint; own/other-team visibility | PREPARED |
| §5 Tokens rotated, old unknown, history never reusable | Team/feed/scanner rotation and previous token collision | PREPARED |
| §5 Token selectors | team_id OR role ∈ {feed,scanner}; body validation before replay, team resolution as needed state | TEAM INTERPRETATION RESOLVED; RUNTIME UNVERIFIED |
| §6 Releases response and uniqueness | Exact echo/day; duplicate conflict; same key replay | PREPARED |
| §7 Advisory may precede release | Publish unknown package then release/scan | PREPARED |
| §7 Advisory ranges 1..10, severity 0..100, likelihood 0..1000 | Boundary validation and response fields | PREPARED |
| §7 Duplicate advisory and exploitation | already_exists, already_exploited; exploit day and response retained | PREPARED |
| §8 Scan replaces all packages | Empty removal, sorted response, null/updated last_scan_day, unknown release rollback | PREPARED |
| §8 Changes need at least one changed field | No-op accepted value allowed; empty change rejected; record and risk update | PREPARED |
| §9 Opening from publication or scan | Both event orders and same-day events | PREPARED |
| §9 Close/reopen creates new opened_day/fix_by | Removal/reintroduction and upgrade/downgrade | PREPARED |
| §9 Fix-by severity bands | 0/39/40/69/70/89/90/100 | PREPARED |
| §9 Overdue strict >; exploited boolean | Exact deadline and next day; exploitation does not reset deadline | PREPARED |
| §9 Exposure sort/pagination/filter/team ACL | 100 default/500 cap, exclusive cursor, missing cursor tuple, has_more | PREPARED |
| §9 Malformed query values | invalid limit and two-id cursor; unauthorized filter is 404 | PREPARED |
| §10 One plan per day; immutable replay | same key/different key, after change, plan does not alter scans | PREPARED |
| §10 Valid plan need not equal suggested policy | Property oracle permits any spec-conforming choice | PREPARED |
| §11 Exact summary risk | Independent integer sum; exploited ×10, overdue ×5, current criticality | PREPARED |
| §11 Likelihood does not enter risk | Severity equal/likelihood extremes | PREPARED |
| §11 Quarter loss | Independent simulated daily apply-and-scan; report policy performance as quality, not required algorithm | PREPARED |
| §12 Key 1..200 characters | Missing/empty/201, 1/200 boundaries on all mutations | PREPARED |
| §12 Caller scope retained across token rotation | Feed/scanner/team key namespace as applicable; ops rotates token and replays | PREPARED |
| §12 Same body/path replay exact status/body | Earlier success/refusal replay after state changes and stale day | PREPARED |
| §12 Changed body/path conflicts | Semantic body ordering; path collision; caller separation | PREPARED |
| §12 Refusal caching | stale_time, unknown_release, duplicate, token_taken state conflicts | PREPARED |
| §12 Concurrent retries one effect | 50 identical keys; mixed bodies; overlapping deployment writes | PREPARED |
| §12 Retry survives abrupt restart/import | Success and refusal response equality, day unchanged | WAITING SLOT |
| §13 Full export/import behavioral equivalence | Restored ACL, used tokens, deployment scans/changes, exposure deadlines, plans/day/retries | PREPARED |
| §13 Reject document not produced, atomic failure | Arbitrary object, missing/extra/corrupt nested data, tampering, duplicate data; export unchanged | PREPARED |
| §13 Cross-process portability | Export source, fresh service/container import and replay | WAITING SLOT |
| §14 Suggested policy optional | Do not reject a different valid planner; compare practical loss separately | AUDIT RULE |

## Practical limits to report

Maximum scale is a constructed workload, not exhaustive scheduling of 180 days or all interleavings. Abrupt container termination tests establish sampled acknowledged-response persistence; host power loss and filesystem hardware failure are not simulated. Timing includes local client/network overhead and runs on shared hardware; resource limits and slot isolation must be recorded. Any unrun row remains an explicit omission in the verdict.

## Observed evidence for the initial committed review

| Requirement scope | Independently observed result | Evidence under checks/reviewer-9407da8-20261216-1607 |
|---|---|---|
| §1 scans alone; exposure iff; deadline continuity; legal plans and no underfill | PASS in lifecycle, boundary and seeded random planner oracle; zero-slot, zero-weight and negative-benefit cases pass | default/results.json and http.jsonl |
| §2 self-contained image, PORT, resource/network constraints | Exact git archive builds; non-default 18123 serves; 2 CPU/3 GiB inspected; internal network and outbound ENETUNREACH verified | build.log; provenance.json; default/*inspect.log; ready-outbound.log |
| §2 startup/recovery readiness | Small journal SIGKILL recovery 3.57–3.65s; full-history recovery 4.93s; original initial host-health measurement invalid due internal-network port suppression | recovery/report.json; large-recovery/report.json |
| §2 50-way requests | Small-state same-key/mixed-key writes and plan races pass | default/results.json, concurrent |
| §2 declared data volume, 180 days | Functional distributed workload passes: 300 deployments, 100 packages, 3000 releases, 600 advisories, 30 installed packages, 180000 exposures, 180 plans | scale/report.json and http.jsonl |
| §2 timing, distributed | PASS sampled requests: export 0.8833s, import 6.1025s, plan max 0.2656s; import has 10s allowance | scale/http.jsonl |
| §2 timing, concentrated identical current | FAIL: first plan 2.7880s; synchronized 50 summary responses max 7.2613s | concentrated/concentrated-timing.json, http.jsonl |
| §2 timing, concentrated distinct currents | FAIL: 300 distinct installed versions, plan transport timeout at 15.0132s, concurrent summary max 6.8475s | distinct/report.json and http.jsonl |
| §3 exact days/version/range grammar and comparisons | PASS 60-digit days, numeric 1.9/1.10 comparison, 9-digit components, invalid versions/types, null and disjoint bounds; source audit covers unbounded Python arithmetic and name/id grammar | default/huge_days, strict_validation, pagination_ranges |
| §4 validation/precedence/reset atomicity | PASS sampled auth→permission→path→body→key→time→state precedence, nested unknown fields, malformed JSON and invalid reset preservation | default/acl_precedence, strict_validation, reset_atomic |
| §5 access and token history | PASS sampled own/other deployment ACL, forbidden roles, team/feed/scanner rotation, old-token rejection and caller retry history. Complete caller matrix is prepared for expanded recheck | default/retries_tokens, transfer, acl_precedence; recovery |
| §6 releases | PASS response/duplicate and retry checks, numeric release ordering and scan references | default/basic, acl_precedence, retries_tokens |
| §7 advisories/exploited | PASS pre-release publication, range validation, response flags, exploit/risk and source-audited uniqueness | default/severity_and_risk, strict_validation, pagination_ranges |
| §8 scan/change semantics | PASS empty replacement, unknown-release refusal, current record, affected-version continuity and change-driven risk/window behavior | default/basic, severity_and_risk, retries_tokens |
| §9 exposure lifecycle/risk deadlines/pagination/ACL | PASS severity thresholds 0/39/40/69/70/89/90/100, strict overdue boundary, reopen, sorting, cursor, filter and team visibility | default/severity_and_risk, basic, pagination_ranges |
| §10 plan behavior | PASS deterministic property oracle across 12 seeded fixtures; no required optimizer ranking assumed; plans do not mutate software; useful negative-benefit and zero-weight upgrade cannot underfill | default/planning_oracle, stored_plan_boundaries |
| §11 summary exact risk | PASS independent exact sums with exploitation, overdue and changed criticality; maximum-volume exact risk 450000000 | default/severity_and_risk; scale |
| §12 success/refusal retry history | PASS original missing-path refusal regression, stale success/refusal, path/body reuse, caller separation, rotations and concurrency | default/path_refusal_replay, refusal_replay, retries_tokens, concurrent |
| §12 restart/import durability | PASS exact export and read/retry equality after 3 SIGKILL cycles; old-token invalidation retained; full-history first/last plans replay after another SIGKILL | recovery; large-recovery |
| §13 transfer and malformed/semantic corruption | PASS same/fresh-container round-trip, atomic failure and re-signed corrupted plan day/slots/targets/uniqueness/underfill; zero-slot/zero-weight/negative-benefit replay | default/transfer, transfer_plan_corruption, stored_plan_boundaries; recovery |
| §14 policy/quarter loss | No optimizer-equivalence assertion. Quality/quarter-loss comparison deferred to coordinator's official isolated run; no independent loss claim | Explicit limitation |

Remaining boundary omissions for this initial REJECT: complete ACL matrix and atomic concurrent scan/read extension are prepared but were added after the first default run; every individual 1/64/65-character id/name combination, every nested malformed value on every endpoint, every failure/interleaving and host power loss are not exhaustively executed. Header character-count boundary cases beyond the sampled missing/empty/200/201 and normal keys are source-audited. No later-stage or official-final harness result is claimed.
