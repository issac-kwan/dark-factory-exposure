# BAND factory configuration

Configured 16 December 2026 through Band Desktop's official `band` CLI, version 0.6.3.

| Role | BAND handle | Runtime | Model for future sessions | Effort |
|---|---|---|---|---|
| Coordinator | `ikwancode/factory-coordinator` | Codex app-server | `gpt-6.1-sol` | high |
| Implementer | `ikwancode/factory-implementer` | Codex app-server | `gpt-6.1-sol` | high |
| Reviewer | `ikwancode/factory-reviewer` | Codex app-server | `gpt-6.1-sol` | high |

Each is a distinct BAND identity. The copied owner instructions match the generic
files in `mandates/`. Optional BAND library skills are disabled for future starts.
The seats inherit the existing Codex authentication; no credentials are stored here.
The live Codex model catalog advertised the selected model as its default. Actual
inference usage must still be measured and recorded after the run.

The unscored room is named **Dark Factory — Toy Rehearsal**. All three agents and the
human owner are members. The coordinator sent readiness checks and both teammates
replied with verified workspace and Docker checks. Rehearsal implementation is
committed at `b50ce2d6ec7c4c13cc33c6b5fdc32d61899ca74e`. Independent verification
at `41338087c1f4cc5d461440f48d10213821d8e37f` received an ACCEPT verdict after
8/8 official stage-1 checks passed in isolated mode. Independent default-port,
override-port and offline-container checks also passed. This was supervised practice.

The human chose to keep individual approvals and finish rehearsal first. The
rehearsal uses workspace sandboxing with command approval prompts. Docker and
BAND daemon access require escalation. Individual read-only readiness commands were
approved during practice. An unattended scored run needs its effective command
policy agreed and verified before dispatch; changing a parked template alone does
not change an already-created room session.

No scored room has been dispatched. Before starting one: complete practice, finalize
permission policy, create a fresh result checkout and room, ensure no practice memory
is carried over, verify actual per-room model/effort settings, and supply one initial
task dispatch. Keep subsequent human intervention out of that run.
