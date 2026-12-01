import unittest
from unittest.mock import patch

from ai_engine.evaluation import evaluate, metrics


class MatchingEvaluation(unittest.TestCase):
    def test_labeled_fixture_and_production_eligibility(self):
        with patch('ai_engine.evaluation.assess', side_effect=AssertionError('offline suite called inference')):
            report = evaluate()
        rows = report['examples']
        self.assertEqual(report['sample_size'], 18)
        self.assertEqual(sum(report['categories'].values()), 18)
        self.assertGreater(report['categories']['unexpected_suggestion'], 0)
        self.assertEqual(rows[0]['predicted'], 1)
        self.assertIn('invalid_product', rows[1]['flags'])
        self.assertEqual(rows[1]['predicted'], 2)
        self.assertTrue(all(not row['candidate_ids'] for row in rows if 'manual' in row['flags']))
        self.assertEqual(report['ollama']['attempted'], 0)

    def test_wrong_identity_counts_as_false_positive_and_missed_target(self):
        result = metrics([dict(expected=1, predicted=2), dict(expected=2, predicted=2),
                          dict(expected=None, predicted=None)], 'predicted')
        self.assertEqual(result, dict(tp=1, fp=1, fn=1, precision=.5, recall=.5))
