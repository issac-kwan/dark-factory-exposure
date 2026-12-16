"""Run documented startup verbatim, PORT override and offline runtime checks.

Usage: python3 verification/run_docker_checks.py /absolute/fresh/log/directory
Only containers this invocation creates are stopped. Output is never in the repo.
"""

import json
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True, exist_ok=False)


def command(args, name, **kwargs):
    result = subprocess.run(args, capture_output=True, text=True, **kwargs)
    (OUT / (name + ".log")).write_text(result.stdout + result.stderr)
    assert result.returncode == 0, (args, result.returncode, result.stderr)
    return result.stdout.strip()


def wait_for(url, process=None):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if process is not None and process.poll() is not None:
            raise RuntimeError("documented startup exited early")
        try:
            with urllib.request.urlopen(url + "/health", timeout=1) as response:
                assert json.load(response) == {"status": "ok"}
                return
        except OSError:
            time.sleep(0.1)
    raise TimeoutError("service not healthy within 60 seconds")


def check(url, name):
    command([sys.executable, str(ROOT / "verification/check_counter.py"), url], name)


def main():
    command(["git", "rev-parse", "HEAD"], "implementation-sha", cwd=ROOT)
    documented = re.search(r"```sh\n(.*?)\n```", (ROOT / "stage-1/RUN.md").read_text(), re.S).group(1)
    (OUT / "documented-command.txt").write_text(documented + "\n")
    before = set(command(["docker", "ps", "-q", "--no-trunc"], "containers-before").split())
    owned = None
    with (OUT / "documented-startup.log").open("w") as stream:
        startup = subprocess.Popen(["/bin/sh", "-c", documented], cwd=ROOT / "stage-1", stdout=stream, stderr=subprocess.STDOUT)
        try:
            wait_for("http://127.0.0.1:8080", startup)
            candidates = set(command(["docker", "ps", "-q", "--no-trunc", "--filter", "ancestor=toy-stage-1", "--filter", "publish=8080"], "documented-container").split()) - before
            assert len(candidates) == 1, candidates
            owned = candidates.pop()
            command(["docker", "inspect", owned], "documented-inspect")
            check("http://127.0.0.1:8080", "default-api")
        finally:
            if owned:
                command(["docker", "stop", owned], "documented-stop")
            startup.wait(timeout=60)
        # docker stop may SIGKILL a PID-1 interpreter after its grace period.
        # This is cleanup, not an API or documented-startup failure.
        (OUT / "documented-stop-exit.txt").write_text(str(startup.returncode) + "\n")
        assert startup.returncode in (0, 137, 143), startup.returncode

    owned = command(["docker", "run", "--rm", "-d", "--cpus", "2", "--memory", "3g", "-e", "PORT=9090", "-p", "127.0.0.1::9090", "toy-stage-1"], "override-start")
    try:
        inspection = command(["docker", "inspect", owned], "override-inspect")
        details = json.loads(inspection)[0]
        assert details["HostConfig"]["NanoCpus"] == 2_000_000_000
        assert details["HostConfig"]["Memory"] == 3 * 1024**3
        port = details["NetworkSettings"]["Ports"]["9090/tcp"][0]["HostPort"]
        url = "http://127.0.0.1:" + port
        wait_for(url)
        check(url, "override-api")
    finally:
        command(["docker", "stop", owned], "override-stop")

    owned = command(["docker", "run", "--rm", "-d", "--network", "none", "--cpus", "2", "--memory", "3g", "toy-stage-1"], "offline-start")
    try:
        command(["docker", "inspect", owned], "offline-inspect")
        command(["docker", "exec", "-i", owned, "python", "-", "http://127.0.0.1:8080"], "offline-api", input=(ROOT / "verification/check_counter.py").read_text())
    finally:
        command(["docker", "stop", owned], "offline-stop")
    print("PASS: verbatim RUN.md/default 8080, PORT=9090 under limits, offline runtime; independent API suite passed for all three fresh containers.")
    print("Evidence:", OUT)


if __name__ == "__main__":
    main()
