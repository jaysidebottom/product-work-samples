"""Checks for the December 2026 analysis of the full breeding log. No model execution."""
from collections import Counter
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import history_analysis as h
import noise_analysis as na


class HistoryAnalysisTests(unittest.TestCase):
    def test_log_totals(self):
        runs = Counter()
        for c in h.CYCLES:
            runs[c['phase']] += sum(len(a['runs']) for a in c['arms'].values())
        self.assertEqual(runs, {1: 1524, 2: 73})
        self.assertEqual(Counter(c['phase'] for c in h.CYCLES if c['completed']), {1: 45, 2: 6})

    def test_log_contains_the_featured_experiment(self):
        cycle = next(c for c in h.CYCLES if c['started'] == '2026-03-30T10:41Z')
        for arm in ('exploit', 'contrast', 'placebo'):
            recorded = sorted(na.scores(arm, na.MIDDLEWARE) + na.scores(arm, na.LEDGER))
            self.assertEqual(sorted(h.fitness(cycle, na.IDS[arm])), recorded)

    def test_crossover_outcomes(self):
        self.assertEqual(Counter(k for _, _, k in h.crossovers()),
                         {'copy of a parent': 28, 'copy of the baseline': 10, 'new text': 15})

    def test_recorded_swap_reproduces_the_baseline(self):
        outcomes = h.swap_outcomes()
        self.assertEqual(outcomes[1, 5], 'baseline')
        self.assertEqual(Counter(outcomes.values()), {'combined': 4, 'baseline': 4, 'contrast': 6, 'exploit': 1})

    def test_promotions_and_twins(self):
        rows = {c['agent']: (n, r, h.twin(c, n), c) for c, n, r in h.promotions()}
        self.assertEqual(set(rows), {'agent-research', 'director', 'agent-frontend', 'agent-ml', 'agent-security'})
        self.assertEqual([a for a, (_, r, _, _) in rows.items() if r['promoted']], ['director'])
        self.assertEqual({a for a, (_, _, t, _) in rows.items() if t}, {'director', 'agent-frontend', 'agent-security'})
        for agent, delta in (('director', 0.0292), ('agent-frontend', -0.0229), ('agent-security', -0.0088)):
            _, _, t, c = rows[agent]
            r = h.check_promotion(h.fitness(c, t), h.fitness(c, 'baseline'), h.threshold(c))
            self.assertAlmostEqual(r['delta'], delta, places=4)
            self.assertLess(r['delta'], h.threshold(c))

    def test_identical_pairs_and_changed_candidates(self):
        pairs = h.identical_pairs()
        self.assertEqual(len(pairs), 24)
        self.assertEqual(sum(abs(d) > 0.02 for *_, d in pairs), 12)
        changed = h.changed_candidates()
        self.assertEqual(len(changed), 105)
        self.assertEqual(sum(r['promoted'] for *_, r in changed), 1)
        self.assertLess(abs(h.st.mean(r['delta'] for *_, r in changed)), 0.001)

    def test_confirmed_outages_still_scored(self):
        dead = [c for c in h.CYCLES if 'max_output_tokens' in c]
        self.assertEqual(sum(len(a['runs']) for c in dead for a in c['arms'].values()), 184)
        for c in dead:
            self.assertEqual(c['max_output_tokens'], {'benchmark': 8, 'judge': 8})
            self.assertGreaterEqual(min(s for a in c['arms'] for s in h.fitness(c, a)), 0.425)


if __name__ == '__main__':
    unittest.main()
