"""Run only the official toy stage-1 harness on clean committed HEAD.

Usage: python3 verification/run_official.py /absolute/new/checks/directory
The wrapper saves full revision/attribution, exact argv, stdout/stderr and exit.
It never changes repository files or commits.
"""

import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

repo = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=False)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()


sha = git("rev-parse", "HEAD")
assert not git("diff", "HEAD", "--name-only"), "tracked changes prevent final review"
assert not git("ls-files", "--others", "--exclude-standard", "verification", "stage-1"), "uncommitted reviewed files"
harness = os.environ.get("DARK_FACTORY_HARNESS")
if not harness:
    sys.exit("Set DARK_FACTORY_HARNESS to the absolute path of your harness wrapper.")
argv = [harness,
        "run", "--track", "toy", "--repo", str(repo), "--stage", "1",
        "--mode", "isolated", "--out", str(out / "harness")]
metadata = {"revision": sha, "commit": git("show", "-s", "--format=fuller", "HEAD"),
            "status_before": git("status", "--short"), "argv": argv,
            "shell_command": shlex.join(argv)}
(out / "invocation.json").write_text(json.dumps(metadata, indent=2) + "\n")
print(metadata["shell_command"], flush=True)
with (out / "official-console.log").open("w") as stream:
    result = subprocess.run(argv, cwd=repo, stdout=stream, stderr=subprocess.STDOUT)
metadata.update(exit_code=result.returncode, revision_after=git("rev-parse", "HEAD"),
                status_after=git("status", "--short"), tracked_diff_after=git("diff", "HEAD", "--name-only"))
(out / "result.json").write_text(json.dumps(metadata, indent=2) + "\n")
print((out / "official-console.log").read_text(), flush=True)
assert sha == metadata["revision_after"] and not metadata["tracked_diff_after"], metadata
print("Official harness exit:", result.returncode, "revision:", sha)
sys.exit(result.returncode)
