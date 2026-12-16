"""Checks for the December 2026 placebo analysis. No model execution."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import noise_analysis as na


class NoiseAnalysisTests(unittest.TestCase):
    def assert_gate(self, result, delta, p, promoted):
        self.assertAlmostEqual(result['delta'], delta, places=4)
        self.assertAlmostEqual(result['p_value'], p, places=4)
        self.assertEqual(result['promoted'], promoted)

    def test_ledger_gate_results(self):
        ledger = lambda arm: na.scores(arm, na.LEDGER)
        self.assert_gate(na.gate('placebo', 'baseline', ledger), 0.0973, 0.0103, True)
        self.assert_gate(na.gate('exploit', 'baseline', ledger), 0.1061, 0.0133, True)
        self.assert_gate(na.gate('exploit', 'placebo', ledger), 0.0088, 0.1903, False)

    def test_pooled_gate_results(self):
        self.assert_gate(na.gate('placebo', 'baseline'), 0.1387, 0.0994, False)
        self.assert_gate(na.gate('exploit', 'baseline'), 0.2031, 0.0361, True)
        self.assert_gate(na.gate('exploit', 'placebo'), 0.0644, 0.1732, False)

    def test_judge_extract_matches_published_baseline_runs(self):
        for benchmark, rows in na.JUDGE['benchmarks'].items():
            self.assertEqual([r['fitness'] for r in rows], na.scores('baseline', benchmark))
            self.assertEqual([r['acceptance_score'] for r in rows],
                             na.scores('baseline', benchmark, 'acceptance'))
        self.assertEqual(na.JUDGE['source']['prompt_hash'], na.DATA['baseline']['recorded_prompt_hash'])

    def test_formula_reproduces_every_recorded_baseline_fitness(self):
        for rows in na.JUDGE['benchmarks'].values():
            for r in rows:
                expected = na.W_ACCEPTANCE * r['acceptance_score'] + na.W_QUALITY * r['code_quality_score']
                self.assertAlmostEqual(expected, r['fitness'], places=4)

    def test_placeholder_found_only_on_ledger(self):
        self.assertEqual(len(na.placeholder_runs(na.LEDGER)), 2)
        self.assertEqual(na.placeholder_runs(na.MIDDLEWARE), [])

    def test_ledger_gain_parts_sum_and_acceptance_gate_fails(self):
        for arm in ('placebo', 'exploit'):
            a, q = na.ledger_gap_parts(arm)
            gain = na.gate(arm, 'baseline', lambda x: na.scores(x, na.LEDGER))['delta']
            self.assertAlmostEqual(a + q, gain, places=4)
            self.assertGreater(q / (a + q), 0.85)
            acceptance = na.gate(arm, 'baseline', lambda x: na.scores(x, na.LEDGER, 'acceptance'))
            self.assert_gate(acceptance, 0.0555, 0.25, False)

    def test_implied_quality_rejects_other_scoring_branch(self):
        for acceptance in (0, 0.5):
            with self.assertRaises(ValueError):
                na.implied_quality(0.5, acceptance)

    def test_resampling_and_sample_size(self):
        pool, over, passed = na.unchanged_prompt_rates()
        sd = na.st.stdev(pool)
        self.assertEqual((min(pool), max(pool)), (0.05, 0.585))
        self.assertAlmostEqual(sd, 0.2438, places=4)
        self.assertAlmostEqual(over, 0.442, places=3)
        self.assertAlmostEqual(passed, 0.070, places=3)
        self.assertEqual([na.runs_per_arm(sd, e) for e in (0.02, 0.05, 0.10, 0.20)], [1838, 295, 74, 19])


if __name__ == '__main__':
    unittest.main()
