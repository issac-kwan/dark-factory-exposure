"""Run unmodified official sample functions through an in-process HTTPX transport.

This checks the application contract, not HTTP serving, browser behavior, Docker
isolation or official harness acceptance. No official test source is modified.
"""
import importlib.util
import inspect
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import uuid

ROOT = Path(__file__).resolve().parents[5]
TARGET = Path(__file__).resolve().parents[2]
OFFICIAL = ROOT / 'starfield-buildathon-2026'
sys.path[:0] = [str(TARGET), str(OFFICIAL), str(OFFICIAL / 'challenges/exposure/test')]
import httpx
import fixtures as fx
import world_1
from harness.http import Api
from service import Store
from domain import canonical


def run():
    reports = []
    with tempfile.TemporaryDirectory() as directory:
        store = Store(str(Path(directory) / 'state.sqlite3'))
        timings = []
        def handle(request):
            started = time.perf_counter()
            status, body = store.request(request.method, request.url.raw_path.decode(),
                request.headers.get('Authorization', ''), request.headers.get('Idempotency-Key'), request.content)
            timings.append((request.method, request.url.path, time.perf_counter() - started))
            return httpx.Response(status, content=b'' if body is None else canonical(body).encode(), request=request)
        transport = httpx.MockTransport(handle)
        def client(token=None):
            api = Api.__new__(Api)
            api.base_url, api.token = 'http://inprocess', token
            api._client = httpx.Client(base_url=api.base_url, transport=transport)
            return api
        service = world_1.Http.__new__(world_1.Http)
        service.client = httpx.Client(base_url='http://inprocess', transport=transport)
        service.limit, service.calls, service.slowest = 1, 0, 0
        def post(caller, path, body, key=None):
            return caller.post(path, json=body, idempotency_key=key or uuid.uuid4().hex)
        def fleet():
            body = fx.fleet()
            service.reset(body)
            teams = {row['team_id']: client(row['token']) for row in body['teams']}
            return SimpleNamespace(body=body, feed=client(fx.FEED), scanner=client(fx.SCANNER),
                ops=client(fx.OPS), team=teams.__getitem__)
        # Import fixture builders without loading or changing the official pytest configuration.
        spec = importlib.util.spec_from_file_location('official_fixture_builders', OFFICIAL / 'challenges/exposure/test/conftest.py')
        builders = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builders)
        for stage in range(1, 5):
            spec = importlib.util.spec_from_file_location(f'official_stage{stage}_samples', OFFICIAL / f'challenges/exposure/test/stage_{stage}/test_sample.py')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            for name, function in inspect.getmembers(module, inspect.isfunction):
                if not name.startswith('test_'):
                    continue
                parameters = inspect.signature(function).parameters
                if 'dashboard' in parameters:
                    reports.append(dict(stage=stage, name=name, status='BLOCKED', reason='browser and HTTP listener unavailable'))
                    continue
                variants = [{}]
                for mark in getattr(function, 'pytestmark', ()):
                    if mark.name == 'parametrize':
                        keys, values = mark.args[:2]
                        keys = [key.strip() for key in keys.split(',')] if isinstance(keys, str) else keys
                        variants = [dict(zip(keys, value if len(keys) > 1 else (value,))) for value in values]
                for variant in variants:
                    one = fleet()
                    arguments = dict(fleet=one, client=client, post=post, service=service, **variant)
                    arguments['act'] = builders.act.__wrapped__(one, post)
                    if 'libz' in parameters:
                        arguments['libz'] = module.libz.__wrapped__(one, post)
                    started = time.perf_counter()
                    try:
                        function(**{key: arguments[key] for key in parameters})
                    except Exception as error:
                        reports.append(dict(stage=stage, name=name, variant=variant, status='FAIL', error=str(error)))
                        print(json.dumps(reports[-1]), flush=True)
                        raise
                    reports.append(dict(stage=stage, name=name, variant=variant, status='PASS', seconds=time.perf_counter()-started))
                    print(json.dumps(reports[-1]), flush=True)
        result = dict(mode='in-process application only; not official harness', tests=reports,
            requests=len(timings), max_request_seconds=max(row[2] for row in timings))
        store.db.close()
        return result


if __name__ == '__main__':
    result = run()
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: value for key, value in result.items() if key != 'tests'}))
