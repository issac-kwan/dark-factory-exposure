# Independent Stage 1 verification

All verification is local. The official final isolated Stage 1 harness is the coordinator's separate check. These checks derive from the complete Stage 1 specification, not the shipped suite. No later-stage materials are used.

`supplementary.py` is a stdlib-only destructive HTTP verifier for a disposable service. It checks behavior and plan invariants without assuming a particular ranking algorithm. Its default cases cover validation, full caller permissions, error precedence, refusal replay, token rotation, range/lifecycle/risk arithmetic, huge days, pagination, semantic import corruption, concurrency and planning. Optional workloads cover all declared volumes over 180 days and concentration of releases/advisories on one package, including 300 distinct installed versions.

`container_driver.py` builds a clean archived source revision and starts an image with 2 CPU, 3 GiB, a non-default PORT and an internal network. `client_driver.py` runs the verifier in a separate client container on that network. Internal networks suppress host published ports on the tested Docker Desktop configuration, so the initial host-health setup failure is preserved and subsequent measurements use container-to-container HTTP. `recovery_driver.py` performs exact-container SIGKILL/start cycles and uses `recovery_probe.py` for HTTP-only state/retry checks, including a fresh-container import and a separate full-history recovery.

Example commands from the repository root (replace placeholders with new unique local paths):

```sh
git archive <full-sha> stage-1 | tar -x -C <private-build-dir>
python3 stage-1/verification/container_driver.py --context <private-build-dir>/stage-1 --out <checks-dir> --revision <full-sha> --tag exposure-review:<short-sha>
python3 stage-1/verification/client_driver.py --out <checks-dir> --phase default
python3 stage-1/verification/recovery_driver.py --out <checks-dir>
python3 stage-1/verification/client_driver.py --out <checks-dir> --phase scale
python3 stage-1/verification/recovery_driver.py --out <checks-dir> --large
python3 stage-1/verification/client_driver.py --out <checks-dir> --phase concentrated
python3 stage-1/verification/client_driver.py --out <checks-dir> --phase distinct
```

Run phases sequentially: each resets or depends on the disposable service's state. The `scale` phase is followed immediately by `--large` recovery. Small-state recovery seeds its own fixture. Drivers preserve command arguments, exit codes, full output, image/container/network provenance, HTTP event logs and summaries in the checks directory. Never target another participant's container or production service. Normal command permission mechanisms still apply.

Scale runs intentionally collect all latency observations without aborting at the first slow seed operation; a functional PASS does not establish timing conformance. Interpret per-request limits separately: reset/import 10 seconds, every other request 1 second. The concentrated phase explicitly fails if its plan or 50-client summary latency exceeds 1 second. The client transport timeout is 15 seconds and failures are preserved.

Version-specific verdicts and a requirements matrix distinguish observed passes, source-audit evidence and untested boundaries. Accepted checkpoints do not prove all schedules, host power-loss durability or policy optimality. Client containers have their own 2 CPU/3 GiB allowance and Docker Desktop/host overhead is included in HTTP measurements.
