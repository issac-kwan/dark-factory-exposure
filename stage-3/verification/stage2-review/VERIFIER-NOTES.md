# Preserved verifier/setup issues

The initial unprivileged build driver could not create the requested external checks directory; Docker socket access was also blocked by the normal sandbox. Concrete driver commands use the normal explicit approval mechanism. These are environment boundaries, not service failures.

The first API run passed11 groups but the retry/precedence group stopped on a verifier error: it changed a freeze's `day` from0 to1 while leaving `from=0`, then incorrectly expected key-reuse409. Body validation precedes replay, so the observed422 was correct. The fixture now changes `from` to1 too, keeping a valid changed body. Only that affected group is rerun in the separate `precedence` phase. Original `api/` logs/results remain unchanged. Production code was not changed.

On18Dec the owner continuation superseded the former cycle-stop. Existing passing browser/API/migration evidence was reused. Only missing recovery/scale and visible-error screenshots were added. Original browser auth/network snapshots occur after recovery, so their names do not establish visible error states; browser-errors/ supplies those captures.

Raw Docker build output contains two trailing-space lines. Those captured logs remain byte-for-byte unchanged; code/document whitespace checks exclude evidence logs. Final staging initially required the normal explicit filesystem escalation for Git's index.lock.
