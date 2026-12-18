"""Serialized reviewer-owned exact-image D3 checks. Never stops unrelated containers."""
import argparse
import hashlib
import io
import json
import pathlib
import subprocess
import tarfile
import tempfile
import time

p = argparse.ArgumentParser()
p.add_argument("--phase", choices=["build", "transfer", "focused", "stop"], required=True)
p.add_argument("--out", required=True)
a = p.parse_args()
revision = "8c9363e0e3201ac95c2a88d45fd08c066f1f0710"
code = pathlib.Path(__file__).resolve().parent
repo = code.parents[2]
root = pathlib.Path(a.out)
root.mkdir(parents=True, exist_ok=True)
out = root / a.phase
assert not out.exists(), "Preserve existing output; use a new unique directory"
out.mkdir()
commands = []
fixture = repo.parent / "checks/reviewer-stage2-d3277cd0-20261217-1455/distributed/large-export.json"
assert hashlib.sha256(fixture.read_bytes()).hexdigest() == "26cf416029a0d27cada85eaafd84be2406360ff9bd8c6b34f50e81474d8bdee2"

def run(argv, label, required=True):
    start = time.perf_counter()
    r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    (out / (label + ".log")).write_text(r.stdout)
    commands.append(dict(argv=argv, returncode=r.returncode, seconds=time.perf_counter() - start))
    (out / "commands.json").write_text(json.dumps(commands, indent=2))
    print(label, r.returncode, r.stdout[-2000:] if label.startswith("client") else r.stdout[-150:], flush=True)
    if required:
        r.check_returncode()
    return r

def ready(container, label):
    start = time.perf_counter()
    run(["docker", "exec", container, "python", "-c", "import time,urllib.request; end=time.monotonic()+60\nwhile True:\n try:\n  assert urllib.request.urlopen('http://127.0.0.1:18123/health',timeout=1).status==200; break\n except Exception:\n  if time.monotonic()>end: raise\n  time.sleep(.05)"], label)
    return time.perf_counter() - start

if a.phase == "build":
    assert run(["git", "-C", str(repo), "rev-parse", "HEAD"], "head").stdout.strip() == revision
    tree = run(["git", "-C", str(repo), "rev-parse", revision + ":stage-1"], "stage1-tree").stdout.strip()
    assert tree == "932512dce85c50be7020f46356601fa6049935f9"
    context = pathlib.Path(tempfile.mkdtemp(prefix="stage2-d3-exact-"))
    archive = subprocess.check_output(["git", "-C", str(repo), "archive", revision, "stage-2"])
    tarfile.open(fileobj=io.BytesIO(archive)).extractall(context, filter="data")
    name = "exposure-stage2-d3-review-" + str(time.time_ns())
    tag = "exposure-stage2-d3-review:" + revision[:8]
    run(["docker", "version"], "docker-version")
    run(["docker", "build", "--progress=plain", "-t", tag, str(context / "stage-2")], "image-build")
    image = json.loads(run(["docker", "image", "inspect", tag], "image-inspect").stdout)[0]["Id"]
    network = run(["docker", "network", "create", "--internal", "--label", "exposure.review=" + revision, name], "network-create").stdout.strip()
    start = time.perf_counter()
    container = run(["docker", "run", "-d", "--name", name, "--cpus", "2", "--memory", "3g", "--network", network, "-e", "PORT=18123", image], "service-start").stdout.strip()
    meta = dict(revision=revision, image=image, name=name, network=network, container=container, context=str(context), frozen_stage1_tree=tree)
    (root / "provenance.json").write_text(json.dumps(meta, indent=2))
    ready(container, "ready")
    meta["startup_seconds"] = time.perf_counter() - start
    (root / "provenance.json").write_text(json.dumps(meta, indent=2))
    run(["docker", "inspect", container], "container-inspect")
    run(["docker", "network", "inspect", network], "network-inspect")
    run(["docker", "exec", container, "python", "-c", "import socket;s=socket.socket();s.settimeout(1);r=s.connect_ex(('1.1.1.1',443));print(r);assert r!=0"], "outbound-blocked")
    raise SystemExit(0)

meta = json.loads((root / "provenance.json").read_text())
assert meta["revision"] == revision

def client(script, extra, label, name=None, directory=None):
    dest = out / (directory or label)
    dest.mkdir(exist_ok=True)
    return run(["docker", "run", "--rm", "--cpus", "2", "--memory", "3g", "--network", meta["network"], "-v", str(code) + ":/verification:ro", "-v", str(dest) + ":/out", "-v", str(fixture) + ":/fixtures/large-export.json:ro", meta["image"], "python", "/verification/" + script, "--url", "http://" + (name or meta["name"]) + ":18123", "--out", "/out"] + extra, label, required=False).returncode

def crash(label):
    run(["docker", "kill", "--signal=KILL", meta["container"]], label + "-kill")
    start = time.perf_counter()
    run(["docker", "start", meta["container"]], label + "-restart")
    ready(meta["container"], label + "-ready")
    return time.perf_counter() - start

exitcode = 0
if a.phase == "transfer":
    args = ["--document", "/fixtures/large-export.json"]
    exitcode = client("transfer_probe.py", args + ["--action", "import"], "client-import")
    if not exitcode:
        elapsed = crash("large")
        (out / "recovery-seconds.json").write_text(json.dumps(dict(seconds=elapsed)))
        exitcode = client("transfer_probe.py", args + ["--action", "check"], "client-restart-check")
        fresh_name = meta["name"] + "-fresh"
        fresh = run(["docker", "run", "-d", "--name", fresh_name, "--network", meta["network"], "--cpus", "2", "--memory", "3g", "-e", "PORT=18123", meta["image"]], "fresh-start").stdout.strip()
        (out / "fresh-owned-container.json").write_text(json.dumps(dict(container=fresh)))
        try:
            ready(fresh, "fresh-ready")
            exitcode = max(exitcode, client("transfer_probe.py", args + ["--action", "fresh"], "client-fresh", name=fresh_name))
        finally:
            run(["docker", "stop", fresh], "fresh-stop")
elif a.phase == "focused":
    exitcode = client("transfer_probe.py", ["--action", "corruption"], "client-corruption")
    exitcode = max(exitcode, client("api_checks.py", ["--strict-timing", "--only", "planner_oracle,sharing_freezes_yanks,freeze_boundaries,transfer_corruption"], "client-planner"))
    args = ["--legacy", "/verification/genuine-stage1-refusals.json"]
    seed = client("migration_probe.py", args + ["--action", "seed"], "client-legacy-seed", directory="legacy")
    exitcode = max(exitcode, seed)
    if not seed:
        (out / "legacy-recovery-seconds.json").write_text(json.dumps(dict(seconds=crash("legacy"))))
        exitcode = max(exitcode, client("migration_probe.py", args + ["--action", "check"], "client-legacy-check", directory="legacy"))
elif a.phase == "stop":
    run(["docker", "logs", meta["container"]], "service-final")
    run(["docker", "stop", meta["container"]], "stop")
    run(["docker", "inspect", meta["container"]], "final-inspect")
if a.phase != "stop":
    run(["docker", "stats", "--no-stream", meta["container"]], "stats", required=False)
    run(["docker", "logs", meta["container"]], "service-log", required=False)
(out / "phase-result.json").write_text(json.dumps(dict(phase=a.phase, returncode=exitcode)))
raise SystemExit(exitcode)
