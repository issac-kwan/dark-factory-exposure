# Exposure Stage 1 supervised development

This room will produce a local, self-contained Stage 1 HTTP service for the owner's review. This is supervised development with individual command approvals, not an autonomous scored run. No publication or later-stage work is authorized.

1. Coordinator reads the participant guide and supplied Stage 1 spec, confirms all configured seats are present, and supplies complete handoffs.
2. Implementer owns Stage 1 source, Dockerfile and RUN.md, develops from the full specification, and provides an attributable full committed revision.
3. Reviewer independently audits the full specification and owns supplementary verification artifacts. Initial audit is read-only; repository writer and heavy-check slots are serialized. Reviewer exchanges direct addressed handoffs and findings with implementer.
4. After corrections, reviewer builds and checks the exact revision for crash durability, concurrency, retries and precedence, state transfer, access control, arithmetic/version boundaries and plan invariants.
5. Coordinator independently checks the revision and runs the official final Stage 1 harness in isolated mode. Automatic next-stage probing does not authorize later-stage materials.
6. Coordinator updates local result documentation, preserving failures and reporting exact revisions, architecture, commands, measured results, risks and blockers. All work stays local and stops after Stage 1.

Acceptance requires full-spec audit, self-contained container startup, independently reproduced supplementary checks and explicit verdicts on committed revisions. Partial shipped-suite success alone is insufficient. No room export, usage measurement or eligibility is invented.


## Final status
Stage 1 passed official isolated checks and supplementary verification. Factory workers were stopped to bound usage. See STAGE-1-RESULT.md and TOKEN-USAGE.md. Full room export remains unavailable through the browser download bridge.
