import io
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from test_hermes_transport import Client


class WorkerTest(unittest.TestCase):
    def test_worker_synthetic_transport_and_read_only_credentials(self):
        import hermes_worker
        client = Client()
        client.__enter__ = lambda: client
        # special methods must live on the class
        class ContextClient:
            def __init__(self, **kwargs):
                self.kwargs = kwargs
                self.client = client
            def __enter__(self): return self.client
            def __exit__(self, *args): pass
        seen = []
        def credentials(**kw):
            seen.append(kw)
            return {'provider':'openai-codex','base_url':'https://chatgpt.com/backend-api/codex','api_key':'dummy'}
        modules = {
            'httpx': types.SimpleNamespace(Client=ContextClient),
            'hermes_cli': types.ModuleType('hermes_cli'),
            'hermes_cli.auth_codex': types.SimpleNamespace(resolve_codex_runtime_credentials=credentials),
            'agent': types.ModuleType('agent'),
            'agent.codex_headers': types.SimpleNamespace(codex_cloudflare_headers=lambda token: {}),
        }
        stdin = io.StringIO(json.dumps({'question':'Compare mobile','result':{'rows':[]}}))
        output = io.StringIO()
        with patch.dict(sys.modules, modules), patch.object(sys, 'stdin', stdin), redirect_stdout(output):
            hermes_worker.main()
        self.assertEqual(seen, [{'read_only':True}])
        self.assertEqual(json.loads(output.getvalue()), 'Hipótese')
        self.assertNotIn('dummy', output.getvalue())
        self.assertTrue(client.response.closed)

    def test_missing_optional_dependencies_fails_explicitly(self):
        from hermes_optional import infer, InferenceError
        with patch('hermes_optional._run_worker', side_effect=OSError('secret')):
            with self.assertRaises(InferenceError) as error:
                infer('Compare mobile', {'rows':[]})
        self.assertNotIn('secret', str(error.exception))

    def test_timeout_is_reported_without_partial_answer(self):
        import subprocess
        from hermes_optional import infer, InferenceError
        with patch('hermes_optional._run_worker', side_effect=subprocess.TimeoutExpired('worker', 25)):
            with self.assertRaises(InferenceError):
                infer('Compare mobile', {'rows':[]})

    def test_worker_subprocess_with_fake_modules_and_transport(self):
        from hermes_optional import infer
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            for package in ('hermes_cli', 'agent'):
                (path / package).mkdir()
                (path / package / '__init__.py').write_text('')
            (path / 'hermes_cli' / 'auth_codex.py').write_text(
                "def resolve_codex_runtime_credentials(*, read_only):\n"
                " assert read_only is True\n"
                " return {'provider':'openai-codex','base_url':'https://chatgpt.com/backend-api/codex','api_key':'dummy'}\n")
            (path / 'agent' / 'codex_headers.py').write_text('def codex_cloudflare_headers(token): return {}\n')
            (path / 'httpx.py').write_text('''
class Response:
 status_code=200
 headers={'content-type':'text/event-stream'}
 def __enter__(self): return self
 def __exit__(self, *a): pass
 def iter_raw(self, chunk_size):
  yield b'data: {"type":"response.output_text.delta","delta":"Hipotese teste"}\\n\\n'
  yield b'data: {"type":"response.completed","response":{"status":"completed","output":[{"type":"message","role":"assistant","content":[{"type":"output_text","text":"Hipotese teste"}]}]}}\\n\\n'
class Client:
 def __init__(self, **kwargs): assert kwargs['trust_env'] is False and kwargs['follow_redirects'] is False
 def __enter__(self): return self
 def __exit__(self, *a): pass
 def stream(self, method, url, **kwargs): return Response()
''')
            with patch.dict(os.environ, {'PYTHONPATH': root}):
                self.assertEqual(infer('Compare mobile', {'rows': []}), 'Hipotese teste')
