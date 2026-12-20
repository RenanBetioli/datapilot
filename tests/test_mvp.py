import unittest
import datapilot

class MVPTest(unittest.TestCase):
    def test_quality_detects_invalid_and_zero_visits(self):
        quality = datapilot.check_quality([(1, 2), (0, 0), (10, 5), (-1, 0)])
        self.assertEqual(quality['invalid_rows'], 2)
        self.assertEqual(quality['zero_visits'], 1)
    def test_comparison_variants_are_explicit_and_reject_extra_filters(self):
        self.assertEqual(datapilot.classify('Comparar conversão por canal'), 'channel:queda')
        self.assertEqual(datapilot.classify('Compare a conversao por canal?'), 'channel:queda')
        self.assertIsNone(datapilot.classify('Compare a conversão por canal e estado'))

    def test_portuguese_comparison_and_unknown(self):
        self.assertIsNotNone(datapilot.classify('Compare a taxa de conversão por canal'))
        self.assertIsNone(datapilot.classify('Qual a receita por canal?'))

    def test_approved_channel_analysis_has_reproducible_evidence(self):
        selected = datapilot.plan(datapilot.classify('Compare a taxa de conversão por canal'))
        with self.assertRaises(PermissionError):
            datapilot.execute(selected['id'], False)
        result = datapilot.execute(selected['id'], True)
        self.assertTrue(result['rows'])
        self.assertIn('quality', result)
        self.assertIn('sql', result)
        self.assertIn('hipóteses', result)
        self.assertEqual(result, datapilot.execute(selected['id'], True))

    def test_channel_web_result_has_rows_not_nested(self):
        from test_app import WebTest
        import server
        server.TOKEN = 'test-token'
        client = WebTest()
        status, plan = client.request('/api/plan', {'question': 'Compare a taxa de conversão por canal'})
        self.assertTrue(status.startswith('200'))
        status, result = client.request('/api/run', {'id': plan['id'], 'approved': True})
        self.assertIsInstance(result['rows'], list)
        self.assertIn('quality', result)
