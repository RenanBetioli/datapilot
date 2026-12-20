import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch
import unittest

from hermes_optional import consume_stream, InferenceError


def event(data):
    return b'data: ' + json.dumps(data).encode() + b'\n\n'


def stream(*events):
    yield from (event(e) for e in events)


def iter_bytes(*chunks):
    yield from chunks


class WorkerLimitTest(unittest.TestCase):
    @unittest.skipUnless(sys.platform.startswith('linux'), 'requires Linux /proc')
    def test_timeout_kills_same_group_descendant(self):
        import hermes_optional
        with tempfile.TemporaryDirectory() as root:
            pidfile = Path(root, 'pid')
            Path(root, 'hermes_worker.py').write_text(
                'import os, time\n'
                'pid = os.fork()\n'
                'if pid == 0:\n'
                f' open({str(pidfile)!r}, "w").write(str(os.getpid()))\n'
                'while True: time.sleep(1)\n')
            with patch.object(hermes_optional, '__file__', str(Path(root, 'hermes_optional.py'))):
                with self.assertRaises(InferenceError):
                    hermes_optional._run_worker({}, {'PATH': os.defpath}, timeout=1)
            self.assertTrue(pidfile.exists(), 'descendant did not start')
            pid = int(pidfile.read_text())
            stat = Path(f'/proc/{pid}/stat')
            for _ in range(100):
                if not stat.exists() or stat.read_text().split()[2] == 'Z':
                    break
                time.sleep(.01)
            else:
                self.fail('descendant remained running')

    @unittest.skipUnless(os.name == 'posix', 'process groups require POSIX')
    def test_overflow_stops_worker_without_waiting_for_timeout(self):
        import hermes_optional
        with tempfile.TemporaryDirectory() as root:
            Path(root, 'hermes_worker.py').write_text(
                'import os, time\nos.write(1, b"x" * 10000)\ntime.sleep(20)\n')
            finished = threading.Event()
            errors = []
            def run():
                try:
                    hermes_optional.infer('question', {})
                except Exception as exc:
                    errors.append(exc)
                finally:
                    finished.set()
            with patch.object(hermes_optional, '__file__', str(Path(root, 'hermes_optional.py'))):
                thread = threading.Thread(target=run, daemon=True)
                thread.start()
                self.assertTrue(finished.wait(2), 'output overflow did not stop worker promptly')
                self.assertIsInstance(errors[0], InferenceError)


class StreamConsistencyTest(unittest.TestCase):
    @staticmethod
    def valid_prefix():
        return event({'type': 'response.output_text.delta', 'delta': 'safe'}) + event(
            {'type': 'response.completed', 'response': {'status': 'completed', 'output': [
                {'type': 'message', 'role': 'assistant', 'content': [{'type': 'output_text', 'text': 'safe'}]}]}})

    def test_terminal_trailing_events_and_truncated_frames_fail_closed(self):
        prefix = self.valid_prefix()
        done = b'data: [DONE]\n\n'
        failed = event({'type': 'response.failed'})
        for chunks in ((prefix + done + failed,), (prefix + done, failed),
                       (prefix + b'data: {"type":"response.failed"',),
                       (prefix + done + b'data: {"type":"response.failed"',)):
            with self.subTest(chunks=chunks), self.assertRaises(InferenceError):
                consume_stream(iter_bytes(*chunks))

    def test_eof_after_completed_or_done_and_sse_keepalives(self):
        prefix = self.valid_prefix()
        for suffix in (b'', b'data: [DONE]\n\n', b': heartbeat\n\n',
                       b'data: [DONE]\n\n: heartbeat\n', b'\n'):
            for ending in (b'\n', b'\r\n', b'\r'):
                wire = (prefix + suffix).replace(b'\n', ending)
                with self.subTest(suffix=suffix, ending=ending):
                    self.assertEqual(consume_stream(iter_bytes(*(bytes([b]) for b in wire))), 'safe')

    def test_terminal_state_rejects_duplicate_done_fields_and_partial_comments(self):
        prefix = self.valid_prefix()
        done = b'data: [DONE]\n\n'
        for suffix in (done + done, done + b'event: message\n\n',
                       b'data:\n\n', b'data: [DONE]\n', done + b': partial'):
            with self.subTest(suffix=suffix), self.assertRaises(InferenceError):
                consume_stream(iter_bytes(prefix, suffix))

    def test_failure_after_completed_is_not_ignored(self):
        events = (
            {'type': 'response.output_text.delta', 'delta': 'safe'},
            {'type': 'response.completed', 'response': {'status': 'completed', 'output': [
                {'type': 'message', 'role': 'assistant', 'content': [{'type': 'output_text', 'text': 'safe'}]}]}},
            {'type': 'response.failed'},
        )
        with self.assertRaises(InferenceError):
            consume_stream(stream(*events))

    def test_unknown_event_rejected(self):
        events = (
            {'type': 'response.output_text.delta', 'delta': 'safe'},
            {'type': 'response.some_unexpected_event'},
            {'type': 'response.completed', 'response': {'status': 'completed', 'output': [
                {'type': 'message', 'role': 'assistant', 'content': [{'type': 'output_text', 'text': 'safe'}]}]}},
        )
        with self.assertRaises(InferenceError):
            consume_stream(stream(*events))

    def test_completed_text_must_match_delta(self):
        events = (
            {'type': 'response.output_text.delta', 'delta': 'safe'},
            {'type': 'response.completed', 'response': {'status': 'completed', 'output': [
                {'type': 'message', 'role': 'assistant', 'content': [{'type': 'output_text', 'text': 'different'}]}]}},
        )
        with self.assertRaises(InferenceError):
            consume_stream(stream(*events))
