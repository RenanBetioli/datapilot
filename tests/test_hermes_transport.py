import json
import unittest
from unittest.mock import patch


class Response:
    status_code = 200
    headers = {'content-type': 'text/event-stream', 'content-encoding': 'identity'}
    def __init__(self): self.closed = False
    def __enter__(self): return self
    def __exit__(self, *args): self.closed = True
    def iter_raw(self, chunk_size):
        for item in [{'type':'response.output_text.delta','delta':'Hipótese'}, {'type':'response.completed','response':{'status':'completed','output':[{'type':'message','role':'assistant','content':[{'type':'output_text','text':'Hipótese'}]}]}}]:
            yield b'data: ' + json.dumps(item).encode() + b'\n\n'


class Client:
    def __init__(self): self.response = Response(); self.calls = []
    def stream(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return self.response


class TransportTest(unittest.TestCase):
    def test_only_official_endpoint_and_synthetic_payload(self):
        from hermes_optional import request_inference
        client = Client()
        result = request_inference('Compare mobile', {'rows': []}, {'provider':'openai-codex','base_url':'https://chatgpt.com/backend-api/codex','api_key':'dummy'}, client, {})
        self.assertEqual(result, 'Hipótese')
        self.assertTrue(client.response.closed)
        method, url, kwargs = client.calls[0]
        self.assertEqual((method,url), ('POST','https://chatgpt.com/backend-api/codex/responses'))
        self.assertNotIn('tools', kwargs['json'])
        self.assertEqual(kwargs['json']['store'], False)
        self.assertNotIn('dummy', json.dumps(kwargs['json']))

    def test_wrong_provider_or_endpoint_fail_before_request(self):
        from hermes_optional import request_inference, InferenceError
        for provider, base in [('other','https://chatgpt.com/backend-api/codex'), ('openai-codex','https://chatgpt.com.evil/backend-api/codex'), ('openai-codex','https://chatgpt.com/backend-api/codex?x=1')]:
            client = Client()
            with self.assertRaises(InferenceError):
                request_inference('Compare mobile', {'rows': []}, {'provider':provider,'base_url':base,'api_key':'dummy'}, client, {})
            self.assertEqual(client.calls, [])
