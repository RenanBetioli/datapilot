import io
import json
import unittest
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults


class HypothesisAPITest(unittest.TestCase):
    def request(self, payload):
        import server
        server.TOKEN = 'test-token'
        body = json.dumps(payload).encode()
        env = {}
        setup_testing_defaults(env)
        env.update(REQUEST_METHOD='POST', PATH_INFO='/api/hypothesis', CONTENT_TYPE='application/json',
                   CONTENT_LENGTH=str(len(body)), HTTP_HOST='127.0.0.1:8765',
                   HTTP_ORIGIN='http://127.0.0.1:8765', HTTP_X_DATAPILOT_TOKEN='test-token',
                   **{'wsgi.input': io.BytesIO(body)})
        status = []
        result = b''.join(server.application(env, lambda s, h: status.append(s)))
        return status[0], json.loads(result)

    @patch('hermes_optional.infer', create=True)
    def test_explicit_consent_and_server_generated_synthetic_result(self, infer):
        infer.return_value = 'Talvez seja sazonal.'
        status, response = self.request({'question':'Compare mobile', 'approved':True, 'consent':True, 'rows':[{'secret':'never send'}]})
        self.assertTrue(status.startswith('200'))
        self.assertEqual(response['hypothesis'], 'Talvez seja sazonal.')
        question, result = infer.call_args.args
        self.assertEqual(question, 'Compare mobile')
        self.assertNotIn('secret', json.dumps(result))
        self.assertNotIn('sql', result)
        self.assertEqual(result['rows'][0]['conversions'], 324)

    @patch('hermes_optional.infer', create=True)
    def test_no_consent_means_no_inference(self, infer):
        status, _ = self.request({'question':'Compare mobile', 'approved':True})
        self.assertTrue(status.startswith('403'))
        infer.assert_not_called()

    @patch('hermes_optional.infer', create=True, side_effect=RuntimeError('secret'))
    def test_provider_failure_is_explicit_without_leaking_details(self, infer):
        status, body = self.request({'question':'Compare mobile','approved':True,'consent':True})
        self.assertTrue(status.startswith('503'))
        self.assertNotIn('secret', json.dumps(body))
