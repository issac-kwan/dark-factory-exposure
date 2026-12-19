"""Additional seeded official-world audits through the application, without sockets."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import time
from inprocess_samples import OFFICIAL, TARGET
import httpx
import world_1
import world_4
from service import Store
from domain import canonical


def run(seed, deployments, packages, advisories, days, profile):
    with tempfile.TemporaryDirectory() as directory:
        store = Store(str(Path(directory) / 'state.sqlite3'))
        timings = []
        def handle(request):
            started = time.perf_counter()
            status, body = store.request(request.method, request.url.raw_path.decode(), request.headers.get('Authorization', ''),
                request.headers.get('Idempotency-Key'), request.content)
            timings.append((request.method, request.url.path, time.perf_counter()-started))
            return httpx.Response(status, content=b'' if body is None else canonical(body).encode(), request=request)
        service = world_1.Http.__new__(world_1.Http)
        service.client = httpx.Client(base_url='http://inprocess', transport=httpx.MockTransport(handle))
        service.limit, service.calls, service.slowest = 1, 0, 0
        started = time.perf_counter()
        played = world_4.World(world_4.make_quarter(seed, deployments=deployments, teams=min(20, deployments),
            packages=packages, advisories=advisories, days=days, profile=profile), service, stage=4)
        played.play()
        world_4.audit(played, days='all')
        report = dict(seed=seed, deployments=deployments, packages=packages, advisories=advisories, days=days,
            profile=profile, seconds=time.perf_counter()-started, requests=len(timings),
            slowest=sorted(timings, key=lambda row: row[2], reverse=True)[:12], status='PASS',
            mode='in-process, unconstrained host, not official isolated acceptance')
        store.db.close()
        service.close()
        return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, default=17)
    parser.add_argument('--deployments', type=int, default=40)
    parser.add_argument('--packages', type=int, default=20)
    parser.add_argument('--advisories', type=int, default=70)
    parser.add_argument('--days', type=int, default=42)
    parser.add_argument('--profile', default='interrupted')
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    report = run(args.seed, args.deployments, args.packages, args.advisories, args.days, args.profile)
    Path(args.out).write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report))
