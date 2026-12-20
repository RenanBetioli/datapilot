import unittest
import io
import json
from wsgiref.util import setup_testing_defaults

class PlanningTest(unittest.TestCase):
    def test_plan_requires_approval_before_query(self):
        import datapilot
        plan = datapilot.plan('mobile:queda')
        self.assertIn('SELECT', plan['sql'])
        with self.assertRaises(PermissionError):
            datapilot.execute(plan['id'], False)

    def test_approved_query_returns_reproducible_synthetic_rows(self):
        import datapilot
        result = datapilot.execute('mobile:queda', True)
        self.assertEqual(result, datapilot.execute('mobile:queda', True))
        self.assertEqual(len(result['rows']), 6)
        self.assertEqual(result['rows'][0]['conversions'], 324)

    def test_rejects_arbitrary_sql_and_nonboolean_approval(self):
        import datapilot
        with self.assertRaises(ValueError):
            datapilot.plan('mobile\'; DROP TABLE funnel; --')
        with self.assertRaises(PermissionError):
            datapilot.execute('mobile', 'true')

    def test_questions_have_explicit_scope_and_unknown(self):
        import datapilot
        self.assertEqual(datapilot.classify('Compare mobile'), 'mobile:queda')
        self.assertIsNone(datapilot.classify('Qual a receita?'))
        self.assertIsNone(datapilot.classify('Por que caiu?'))

class WebTest(unittest.TestCase):
    def test_home_delivers_interface_and_token(self):
        import server
        server.TOKEN = 'test-token'
        env = {}
        setup_testing_defaults(env)
        env.update(REQUEST_METHOD='GET', PATH_INFO='/', HTTP_HOST='127.0.0.1:8765')
        status = []
        body = b''.join(server.application(env, lambda s, h: status.append(s)))
        self.assertTrue(status[0].startswith('200'))
        self.assertIn(b'test-token', body)
        self.assertIn(b'Aprovar', body)

    def request(self, path, payload, token='test-token', origin='http://127.0.0.1:8765'):
        import server
        body = json.dumps(payload).encode()
        env = {}
        setup_testing_defaults(env)
        env.update(REQUEST_METHOD='POST', PATH_INFO=path, CONTENT_TYPE='application/json',
                   CONTENT_LENGTH=str(len(body)), HTTP_HOST='127.0.0.1:8765',
                   HTTP_ORIGIN=origin, HTTP_X_DATAPILOT_TOKEN=token, **{'wsgi.input': io.BytesIO(body)})
        status = []
        result = b''.join(server.application(env, lambda s, h: status.append(s)))
        return status[0], json.loads(result)

    def test_plan_then_explicit_approval(self):
        import server
        server.TOKEN = 'test-token'
        status, planned = self.request('/api/plan', {'question': 'Compare mobile'})
        self.assertTrue(status.startswith('200'))
        self.assertIn('SELECT', planned['sql'])
        status, _ = self.request('/api/run', {'id': planned['id'], 'approved': False})
        self.assertTrue(status.startswith('403'))
        status, result = self.request('/api/run', {'id': planned['id'], 'approved': True})
        self.assertTrue(status.startswith('200'))
        self.assertEqual(result['rows'][0]['conversions'], 324)

    def test_cross_origin_and_missing_token_denied(self):
        import server
        server.TOKEN = 'test-token'
        self.assertTrue(self.request('/api/run', {'id': 'mobile', 'approved': True}, token='')[0].startswith('403'))
        self.assertTrue(self.request('/api/run', {'id': 'mobile', 'approved': True}, origin='https://evil.example')[0].startswith('403'))

class BenchmarkTest(unittest.TestCase):
    def test_benchmark_includes_refusals_and_baseline(self):
        import benchmark
        result = benchmark.run()
        self.assertGreaterEqual(result['total'], 12)
        self.assertGreater(result['pilot_correct'], result['baseline_correct'])
