"""Stage 4 regression boundaries, using durable Store requests without a listener."""
import copy
import concurrent.futures
import tempfile
import unittest
from domain import canonical
from service import Store
import test_service as cases


class Stage4Tests(unittest.TestCase):
    setUp = cases.ServiceTests.setUp
    tearDown = cases.ServiceTests.tearDown
    call = cases.ServiceTests.call
    post = cases.ServiceTests.post
    release = cases.ServiceTests.release
    advisory = cases.ServiceTests.advisory
    scan = cases.ServiceTests.scan
    exposures = cases.ServiceTests.exposures

    def seed(self, severity=90):
        self.release('1.0.0')
        self.release('2.0.0')
        self.advisory(severity=severity)
        self.scan('1.0.0')

    def rows(self, query=''):
        status, result = self.call('GET', '/exposures' + query)
        self.assertEqual(status, 200, result)
        return result['exposures']

    def test_amend_withdraw_deadline_and_same_day_reopening(self):
        self.seed(50)
        self.assertEqual(self.rows()[0]['fix_by'], 90)
        self.post('/advisories/A1/amendments', {'day': 1, 'severity': 90}, status=200)
        self.assertEqual(self.rows()[0]['fix_by'], 7)
        self.assertEqual(self.rows('?as_of=0')[0]['fix_by'], 90)
        self.post('/advisories/A1/amendments', {'day': 2, 'ranges': [{'introduced': '2.0.0', 'fixed': None}]}, status=200)
        self.assertEqual(self.rows(), [])
        self.post('/advisories/A1/amendments', {'day': 2, 'ranges': [{'introduced': None, 'fixed': '2.0.0'}]}, status=200)
        self.assertEqual(self.rows('?as_of=2')[0]['opened_day'], 2)
        first = self.post('/advisories/A1/withdrawal', {'day': 3}, status=200, key='withdraw')
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.post('/advisories/A1/withdrawal', {'day': 3}, status=200, key='withdraw'), first)
        for endpoint, body in [('withdrawal', {'day': 3}), ('amendments', {'day': 3, 'severity': 20}), ('exploited', {'day': 3})]:
            status, result = self.call('POST', '/advisories/A1/' + endpoint, body, 'feed')
            self.assertEqual((status, result['error']['code']), (409, 'withdrawn'))

    def test_late_scans_and_first_greater_day_knowledge_prefix(self):
        self.seed()
        self.scan('2.0.0', 10)
        self.post('/plans', {'day': 20, 'slots': 0}, 'ops')
        self.scan('2.0.0', 6)
        self.assertEqual(self.rows('?as_of=8'), [])
        self.assertEqual(self.rows('?as_of=8&known=10')[0]['version'], '1.0.0')
        self.assertEqual(self.rows('?as_of=8&known=20'), [])
        dep = self.call('GET', '/deployments/d1')[1]['deployment']
        self.assertEqual((dep['last_scan_day'], dep['packages'][0]['version']), (10, '2.0.0'))
        self.assertEqual(self.call('POST', '/deployments/d1/scans', {'day': 5, 'packages': []}, 'scanner')[1]['error']['code'], 'stale_time')
        # Refusals do not move the knowledge cutoff or the high watermark.
        self.assertEqual(self.call('POST', '/releases', {'day': 100, 'package': 'lib', 'version': '1.0.0'}, 'feed')[0], 409)
        self.assertEqual(self.call('GET', '/summary')[1]['day'], 20)

    def test_late_scan_changes_opening_and_preserves_equal_day_order(self):
        self.seed()
        self.scan('2.0.0', 10)
        self.post('/plans', {'day': 14, 'slots': 0}, 'ops')
        self.scan('2.0.0', 4)
        self.scan('1.0.0', 4)
        self.assertEqual(self.rows('?as_of=4')[0]['opened_day'], 4)
        self.assertEqual(self.rows('?as_of=9')[0]['opened_day'], 4)
        self.assertEqual(self.rows('?as_of=10'), [])
        self.scan('1.0.0', 10)
        self.assertEqual(self.rows()[0]['opened_day'], 10)

    def test_late_exploit_uses_effective_since_and_knowledge(self):
        self.seed()
        self.post('/plans', {'day': 10, 'slots': 0}, 'ops')
        self.post('/advisories/A1/exploited', {'day': 12, 'since': 2}, status=200)
        self.assertFalse(self.rows('?as_of=1')[0]['exploited'])
        self.assertTrue(self.rows('?as_of=2')[0]['exploited'])
        self.assertFalse(self.rows('?as_of=2&known=10')[0]['exploited'])
        self.assertTrue(self.rows('?as_of=2&known=12')[0]['exploited'])

    def test_acceptance_overlap_expiry_reopening_and_plans_never_install(self):
        self.seed()
        self.post('/acceptances', {'deployment_id': 'd1', 'advisory_id': 'A1', 'until': 12, 'day': 8}, 'team1')
        self.post('/acceptances', {'deployment_id': 'd1', 'advisory_id': 'A1', 'until': 10, 'day': 8}, 'ops')
        self.assertEqual(self.rows()[0]['accepted_until'], 12)
        self.assertFalse(self.rows()[0]['overdue'])
        summary = self.call('GET', '/summary')[1]
        self.assertEqual((summary['open_exposures'], summary['risk'], summary['overdue']), (1, 0, 0))
        self.assertEqual(self.post('/plans', {'day': 8, 'slots': 1}, 'ops')['plan']['upgrades'], [])
        self.scan('2.0.0', 9)
        self.scan('1.0.0', 10)
        self.assertEqual(self.rows()[0]['accepted_until'], 12)
        self.post('/plans', {'day': 12, 'slots': 1}, 'ops')
        self.assertEqual(self.rows()[0]['accepted_until'], 12)
        self.assertEqual(len(self.post('/plans', {'day': 13, 'slots': 1}, 'ops')['plan']['upgrades']), 1)
        self.assertIsNone(self.rows()[0]['accepted_until'])
        self.assertEqual(self.rows()[0]['version'], '1.0.0')
        self.assertEqual(self.rows('?as_of=8&known=8')[0]['accepted_until'], 12)

    def test_validation_acl_and_failed_mutations_are_atomic(self):
        self.seed()
        for body in ({'day': 0}, {'day': 0, 'severity': True}, {'day': 0, 'ranges': []},
                     {'day': 0, 'ranges': [{'introduced': '2.0.0', 'fixed': '1.0.0'}]},
                     {'day': 0, 'ranges': [{'introduced': 'bad', 'fixed': None}]}):
            self.assertEqual(self.call('POST', '/advisories/A1/amendments', body, 'feed')[0], 422)
        for since in (True, -1, 2, '0', None):
            self.assertEqual(self.call('POST', '/advisories/A1/exploited', {'day': 1, 'since': since}, 'feed')[0], 422)
        body = {'deployment_id': 'd1', 'advisory_id': 'A1', 'until': 10, 'day': 0}
        self.assertEqual(self.call('POST', '/acceptances', body, 'team2')[0], 404)
        self.assertEqual(self.call('POST', '/acceptances', body, 'feed')[0], 403)
        self.assertEqual(self.call('POST', '/acceptances', {**body, 'advisory_id': 'missing'}, 'ops')[1]['error']['code'], 'not_exposed')
        for query in ('?known=0', '?as_of=0&known=1', '?as_of=0&known=-1', '?as_of=0&known=0&known=0'):
            self.assertEqual(self.call('GET', '/exposures' + query)[0], 422)
        self.assertEqual(self.call('GET', '/deployments/d1?as_of=0&known=0')[0], 422)
        self.assertEqual(self.rows()[0]['fix_by'], 7)

    def test_transfer_restart_and_fifty_concurrent_retries(self):
        self.seed()
        body = {'deployment_id': 'd1', 'advisory_id': 'A1', 'until': 30, 'day': 12}
        first = self.call('POST', '/acceptances', body, 'team1', 'accept-key')
        self.post('/advisories/A1/exploited', {'day': 15, 'since': 2}, status=200)
        self.scan('2.0.0', 4)
        doc = self.call('GET', '/_test/export')[1]
        before = self.rows('?as_of=3')
        self.assertEqual(self.call('POST', '/_test/import', doc)[0], 204)
        self.store.db.close()
        self.store = Store(self.filename)
        self.assertEqual(self.rows('?as_of=3'), before)
        self.assertEqual(self.rows('?as_of=3&known=12')[0]['exploited'], False)
        def retry(_):
            return self.store.request('POST', '/acceptances', 'Bearer team1', 'accept-key', canonical(body).encode())
        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
            self.assertEqual(list(executor.map(retry, range(50))), [first] * 50)
        self.assertEqual(len(self.store.state.acceptances['d1', 'A1']), 1)


    def test_genuine_stage3_transfer_preserves_responses_and_history(self):
        import json
        from pathlib import Path
        import subprocess
        import sys
        old_path = Path(__file__).resolve().parents[1] / 'stage-3'
        actions = [
            ('POST', '/_test/reset', cases.RESET, 'ops', 'reset'),
            ('POST', '/releases', {'package': 'lib', 'version': '1.0.0', 'day': 0}, 'feed', 'release'),
            ('POST', '/advisories', {'package': 'lib', 'advisory_id': 'A1', 'ranges': [{'introduced': None, 'fixed': None}], 'severity': 90, 'likelihood': 0, 'day': 0}, 'feed', 'advisory'),
            ('POST', '/deployments/d1/scans', {'day': 1, 'packages': [{'package': 'lib', 'version': '1.0.0'}]}, 'scanner', 'scan'),
            ('POST', '/releases', {'package': 'lib', 'version': '1.0.0', 'day': 1}, 'feed', 'refusal'),
            ('POST', '/tokens', {'role': 'feed', 'token': 'feed-new', 'day': 2}, 'ops', 'rotate'),
            ('POST', '/deployments/d1/changes', {'criticality': 5, 'day': 10}, 'ops', 'change'),
        ]
        script = """import json,sys,tempfile
from service import Store
from domain import canonical
with tempfile.TemporaryDirectory() as directory:
    store=Store(directory+'/state.sqlite3')
    responses=[]
    for method,path,body,token,key in json.load(sys.stdin):
        responses.append(store.request(method,path,'Bearer '+token,key,canonical(body).encode()))
    document=store.request('GET','/_test/export','','',b'')[1]
    print(json.dumps(dict(responses=responses,document=document)))
    store.db.close()
"""
        result = subprocess.run([sys.executable, '-B', '-c', script], cwd=old_path,
            input=json.dumps(actions), text=True, capture_output=True, check=True)
        old = json.loads(result.stdout)
        self.assertEqual(self.call('POST', '/_test/import', old['document'])[0], 204)
        row = self.rows('?as_of=1')[0]
        self.assertEqual((row['opened_day'], row['fix_by'], row['accepted_until']), (1, 8, None))
        self.assertEqual(self.call('GET', '/summary?as_of=1')[1]['risk'], 270)
        for action, expected in zip(actions[1:], old['responses'][1:]):
            method, path, body, token, key = action
            if token == 'feed':
                token = 'feed-new'
            self.assertEqual(self.call(method, path, body, token, key), tuple(expected))
        self.assertEqual(self.call('POST', '/deployments/d1/scans', {'day': 9, 'packages': []}, 'scanner')[1]['error']['code'], 'stale_time')
        self.assertEqual(self.call('GET', '/exposures?as_of=1&known=9')[0], 422)
        self.assertEqual(self.rows('?as_of=1&known=10')[0]['opened_day'], 1)
        made = self.post('/advisories', {'package': 'lib', 'advisory_id': 'A2', 'ranges': [{'introduced': None, 'fixed': None}], 'severity': 40, 'likelihood': 0, 'day': 10}, 'feed-new')['advisory']
        self.assertIsNone(made['amended_day'])
        self.assertIsNone(made['withdrawn_day'])
        self.assertEqual(self.post('/releases', {'package': 'new', 'version': '1.0.0', 'day': 10}, 'feed-new')['release']['requires'], [])
        self.post('/acceptances', {'deployment_id': 'd1', 'advisory_id': 'A1', 'until': 30, 'day': 10}, 'ops')
        self.post('/advisories/A2/amendments', {'day': 11, 'severity': 90}, 'feed-new', 200)
        document = self.call('GET', '/_test/export')[1]
        self.assertEqual(self.call('POST', '/_test/import', document)[0], 204)
        self.store.db.close()
        self.store = Store(self.filename)
        self.assertEqual(self.rows('?as_of=1')[0]['opened_day'], 1)
        self.assertEqual(self.rows()[0]['accepted_until'], 30)
        self.assertEqual(self.call('GET', '/advisories/A2')[1]['advisory']['severity'], 90)


    def test_accepted_dependency_can_upgrade_to_fix_unaccepted_client(self):
        for name in ('lib', 'api'):
            for number in (1, 2):
                body = {'ecosystem': 'wren', 'package': name, 'version': f'{number}.0.0', 'day': 0}
                if name == 'api':
                    body['requires'] = [{'package': 'lib', 'range': {'introduced': f'{number}.0.0', 'fixed': f'{number+1}.0.0'}}]
                self.post('/releases', body)
            self.post('/advisories', {'advisory_id': name, 'ecosystem': 'wren', 'package': name,
                'ranges': [{'introduced': None, 'fixed': '2.0.0'}], 'severity': 90, 'likelihood': 0, 'day': 0})
        self.post('/deployments/d1/scans', {'day': 0, 'packages': [
            {'ecosystem': 'wren', 'package': name, 'version': '1.0.0'} for name in ('api', 'lib')]}, 'scanner', 200)
        self.post('/acceptances', {'deployment_id': 'd1', 'advisory_id': 'lib', 'day': 0, 'until': 20}, 'team1')
        plan = self.post('/plans', {'day': 0, 'slots': 2}, 'ops')['plan']
        self.assertEqual({row['package'] for row in plan['upgrades']}, {'lib', 'api'})
        document = self.call('GET', '/_test/export')[1]
        self.assertEqual(self.call('POST', '/_test/import', document)[0], 204)

    def test_before_publication_and_invalid_day_types(self):
        self.release('1.0.0')
        self.advisory(day=3)
        status, body = self.call('POST', '/advisories/A1/exploited', {'day': 5, 'since': 2}, 'feed')
        self.assertEqual((status, body['error']['code']), (409, 'before_publication'))
        for day in (None, True, '5', [], {}):
            self.assertEqual(self.call('POST', '/advisories/A1/exploited', {'day': day, 'since': 2}, 'feed')[0], 422)
        self.assertIsNone(self.call('GET', '/advisories/A1')[1]['advisory']['exploited_day'])

    def test_stage1_takeover_retains_opened_day_and_original_deadline(self):
        import json
        from pathlib import Path
        document = json.loads((Path(__file__).parent / 'dev-evidence/stage1-export.json').read_text())
        import legacy_domain
        old = legacy_domain.import_document(document)
        self.assertEqual(self.call('POST', '/_test/import', document)[0], 204)
        for did, active in old.exposures.items():
            for aid, expected in active.items():
                row = self.rows('?deployment_id=' + did)[0]
                self.assertEqual(row['opened_day'], expected[0])
                self.assertEqual(row['fix_by'], expected[1])


    def test_acknowledged_stage4_write_survives_process_kill(self):
        import json
        from pathlib import Path
        import subprocess
        import sys
        self.seed()
        script = """import json,sys
from service import Store
from domain import canonical
store=Store(sys.argv[1])
for line in sys.stdin:
    body=json.loads(line)
    print(json.dumps(store.request('POST','/acceptances','Bearer team1','crash-accept',canonical(body).encode())),flush=True)
"""
        body = {'deployment_id': 'd1', 'advisory_id': 'A1', 'day': 12, 'until': 40}
        process = subprocess.Popen([sys.executable, '-B', '-c', script, self.filename],
            cwd=Path(__file__).parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            process.stdin.write(json.dumps(body)+'\n')
            process.stdin.flush()
            acknowledged = json.loads(process.stdout.readline())
            self.assertEqual(acknowledged[0], 201)
        finally:
            process.kill()
            process.communicate(timeout=10)
        self.store.db.close()
        self.store = Store(self.filename)
        self.assertEqual(self.rows()[0]['accepted_until'], 40)
        self.assertEqual(self.call('POST', '/acceptances', body, 'team1', 'crash-accept'), tuple(acknowledged))

    def test_semantically_changed_acceptance_import_rolls_back(self):
        from domain import export_document
        self.seed()
        self.post('/acceptances', {'deployment_id': 'd1', 'advisory_id': 'A1', 'day': 8, 'until': 30}, 'team1')
        original = self.call('GET', '/_test/export')[1]
        modified = copy.deepcopy(original['payload'])
        modified['records'][-1]['response']['acceptance']['until'] = 300
        changed = export_document(modified['initial'], modified['records'], modified['legacy'])
        self.assertEqual(self.call('POST', '/_test/import', changed)[0], 422)
        self.assertEqual(self.call('GET', '/_test/export')[1], original)
        self.assertEqual(self.rows()[0]['accepted_until'], 30)


if __name__ == '__main__':
    unittest.main()
