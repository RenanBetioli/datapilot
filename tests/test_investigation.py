import unittest
import datapilot

class InvestigationTest(unittest.TestCase):
    def test_scenarios_have_multiple_months_and_reconcile_contributions(self):
        for scenario in ('queda', 'mix'):
            result = datapilot.execute('segment:' + scenario, True)
            self.assertGreaterEqual(len({r['period'] for r in result['rows']}), 6)
            self.assertGreaterEqual(sum(r['visits'] for r in result['rows']), 10000)
            self.assertAlmostEqual(sum(x['contribution'] for x in result['comparison']['groups']), result['comparison']['delta'], places=12)
            self.assertIn('sql', result)
            self.assertIn('missing_rows', result['quality'])

    def test_conservative_questions_and_two_scenarios(self):
        self.assertEqual(datapilot.classify('Como variou a conversão por segmento no cenário queda?'), 'segment:queda')
        self.assertEqual(datapilot.classify('Compare a taxa de conversão por canal no cenário mix'), 'channel:mix')
        self.assertIsNone(datapilot.classify('Compare conversão por canal e estado no cenário mix'))
        self.assertIsNone(datapilot.classify('Por que caiu a conversão?'))

    def test_missing_and_invalid_quality(self):
        q = datapilot.check_quality([(None, 2), (2, None), (-1, 0), (1, 2), (0, 0), (10, 5)])
        self.assertEqual(q['missing_rows'], 2)
        self.assertEqual(q['invalid_rows'], 2)
        self.assertEqual(q['zero_visits'], 1)

    def test_known_mix_decomposition_and_filtered_population(self):
        result = datapilot.execute('segment:mix', True)
        c = result['comparison']
        # Jan: 2/3 desktop at 12%, 1/3 mobile at 5%; June weights reverse.
        self.assertAlmostEqual(c['rate_before'], 29 / 300)
        self.assertAlmostEqual(c['rate_after'], 22 / 300)
        self.assertAlmostEqual(c['delta'], -7 / 300)
        self.assertTrue(all(abs(g['rate_effect']) < 1e-12 for g in c['groups']))
        self.assertAlmostEqual(sum(g['mix_effect'] for g in c['groups']), -7 / 300)
        for dimension in ('segment', 'channel'):
            for scenario in ('queda', 'mix'):
                c = datapilot.execute(dimension + ':' + scenario, True)['comparison']
                self.assertAlmostEqual(sum(g['contribution'] for g in c['groups']), c['delta'])
