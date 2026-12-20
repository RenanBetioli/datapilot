import json
import unittest


def event(obj):
    return b'data: ' + json.dumps(obj).encode() + b'\n\n'


class Stream:
    def __init__(self, chunks):
        self.chunks, self.closed = chunks, False
    def __iter__(self):
        yield from self.chunks
    def close(self):
        self.closed = True


class StreamTest(unittest.TestCase):
    def test_normal_stream_is_text_and_closed(self):
        from hermes_optional import consume_stream
        s = Stream([event({'type': 'response.output_text.delta', 'delta': 'Hipótese: revisar o funil.'}),
                    event({'type': 'response.completed', 'response': {'status': 'completed', 'output': [{'type':'message', 'role':'assistant', 'content':[{'type':'output_text', 'text':'Hipótese: revisar o funil.'}]}]}})])
        self.assertEqual(consume_stream(s), 'Hipótese: revisar o funil.')
        self.assertTrue(s.closed)

    def test_oversized_stream_fails_and_closes(self):
        from hermes_optional import consume_stream, InferenceError
        s = Stream([b'x' * 70000])
        with self.assertRaises(InferenceError):
            consume_stream(s)
        self.assertTrue(s.closed)

    def test_provider_error_fails_and_closes(self):
        from hermes_optional import consume_stream, InferenceError
        s = Stream([event({'type': 'error', 'message': 'secret'})])
        with self.assertRaises(InferenceError):
            consume_stream(s)
        self.assertTrue(s.closed)

    def test_event_count_text_and_tool_limits_fail_closed(self):
        from hermes_optional import consume_stream, InferenceError
        streams = [
            [event({'type':'response.created'})] * 513,
            [event({'type':'response.output_text.delta', 'delta':'x' * 4001})],
            [event({'type':'response.output_item.added', 'item':{'type':'function_call'}})],
            [event({'type':'response.output_text.delta', 'delta':'partial'})],
        ]
        for chunks in streams:
            s = Stream(chunks)
            with self.subTest(chunks=len(chunks)), self.assertRaises(InferenceError):
                consume_stream(s)
            self.assertTrue(s.closed)

    def test_expired_deadline_fails_and_closes(self):
        from hermes_optional import consume_stream, InferenceError
        s = Stream([event({'type':'response.output_text.delta', 'delta':'late'})])
        with self.assertRaises(InferenceError):
            consume_stream(s, deadline=0)
        self.assertTrue(s.closed)
