"""Focused maximum-fleet domain timings; excludes transport/container/durable writes."""
import json
from pathlib import Path
import sys
import time
from inprocess_samples import TARGET
from domain import State


def run():
    state = State({'teams': [{'team_id': f't{i}', 'token': f'team{i}'} for i in range(20)],
        'deployments': [{'deployment_id': f'd{i:03}', 'team_id': f't{i%20}', 'criticality': 5, 'windows': list(range(7))} for i in range(300)],
        'feed_token': 'feed', 'scanner_token': 'scanner', 'ops_token': 'ops'})
    for i in range(100):
        for number in range(30):
            state.apply('releases', None, {'package': f'p{i:03}', 'version': f'1.{number}.0', 'day': 0})
    for i in range(600):
        state.apply('advisories', None, {'advisory_id': f'A{i:03}', 'package': f'p{i%30:03}',
            'ranges': [{'introduced': None, 'fixed': '1.29.0'}], 'severity': 80, 'likelihood': 50, 'day': 0})
    packages = [{'package': f'p{i:03}', 'version': '1.0.0'} for i in range(30)]
    for i in range(300):
        state.apply('scans', f'd{i:03}', {'day': 0, 'packages': packages})
    report = dict(mode='in-process domain only, unconstrained host', deployments=300, teams=20,
        packages=100, releases=3000, advisories=600, installed_per_deployment=30, timings={})
    def timed(name, function):
        started = time.perf_counter()
        value = function()
        report['timings'][name] = time.perf_counter()-started
        return value
    for day in range(1, 180):
        # One deployment changes daily. The other 299 keep their initial scans.
        state.apply('scans', 'd000', {'day': day, 'packages': packages})
        state.day = day
    timed('amendment_300_deployment_fanout', lambda: state.apply('amendments', 'A000', {'day': 179, 'severity': 95}))
    timed('late_scan_14_days', lambda: state.apply('scans', 'd000', {'day': 165, 'packages': packages}))
    current = timed('current_summary_180000_exposures', lambda: state.read('summary', None, 'role:ops', {}))
    assert current['open_exposures'] == 180000
    timed('as_of_summary', lambda: state.read('summary', None, 'role:ops', {'as_of': ['160']}))
    timed('known_summary', lambda: state.read('summary', None, 'role:ops', {'as_of': ['160'], 'known': ['170']}))
    plan = timed('plan_1000_slots', lambda: state.plan(179, 1000))
    assert len(plan) == 1000
    report['history_scope'] = '180 days; one deployment scanned daily, 299 initial scans; not exhaustive maximum event history'
    return report


if __name__ == '__main__':
    report = run()
    Path(sys.argv[1]).write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report))
