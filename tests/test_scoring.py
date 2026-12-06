"""Unit tests for taocast.scoring (stdlib unittest, no extra deps)."""

import unittest

from taocast import scoring


class TestBrier(unittest.TestCase):
    def test_perfect(self):
        self.assertAlmostEqual(scoring.brier_score(1.0, 1), 0.0)
        self.assertAlmostEqual(scoring.brier_score(0.0, 0), 0.0)

    def test_worst(self):
        self.assertAlmostEqual(scoring.brier_score(1.0, 0), 1.0)
        self.assertAlmostEqual(scoring.brier_score(0.0, 1), 1.0)

    def test_example(self):
        self.assertAlmostEqual(scoring.brier_score(0.7, 1), 0.09)

    def test_reward(self):
        self.assertAlmostEqual(scoring.brier_reward(0.7, 1), 0.91)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            scoring.brier_score(1.5, 1)
        with self.assertRaises(ValueError):
            scoring.brier_score(0.5, 2)


class TestCalibration(unittest.TestCase):
    def test_neutral_when_short_history(self):
        self.assertEqual(scoring.calibration_reward([(0.7, 1)]), 0.5)
        self.assertEqual(scoring.calibration_reward([]), 0.5)

    def test_perfect_calibration(self):
        # 7/10 at p=0.7 -> perfectly calibrated
        history = [(0.7, 1)] * 7 + [(0.7, 0)] * 3
        self.assertAlmostEqual(scoring.calibration_reward(history), 1.0, places=6)

    def test_bad_calibration(self):
        # claims 0.9, never happens
        history = [(0.9, 0)] * 10
        self.assertLess(scoring.calibration_reward(history), 0.3)


class TestUniqueness(unittest.TestCase):
    def test_accurate_contrarian_gets_bonus(self):
        bonus = scoring.uniqueness_bonus(0.9, 0.5, 1)
        self.assertAlmostEqual(bonus, 0.4 * (1 - 0.01), places=6)

    def test_wrong_contrarian_gets_nothing(self):
        self.assertAlmostEqual(scoring.uniqueness_bonus(0.9, 0.5, 0), 0.0, places=6)

    def test_herd_gets_nothing(self):
        self.assertAlmostEqual(scoring.uniqueness_bonus(0.5, 0.5, 1), 0.0)


class TestComposite(unittest.TestCase):
    def test_range(self):
        for p in (0.02, 0.5, 0.98):
            for outcome in (0, 1):
                c = scoring.composite_score(p, outcome, 0.5, [(0.7, 1)] * 6)
                self.assertGreaterEqual(c["composite"], 0.0)
                self.assertLessEqual(c["composite"], 1.0)

    def test_accurate_beats_wrong(self):
        good = scoring.composite_score(0.9, 1, 0.5, [(0.7, 1)] * 6)["composite"]
        bad = scoring.composite_score(0.1, 1, 0.5, [(0.7, 1)] * 6)["composite"]
        self.assertGreater(good, bad)


class TestWeights(unittest.TestCase):
    def test_sum_is_65535(self):
        w = scoring.to_yuma_weights({"a": 0.8, "b": 0.5, "c": 0.2})
        self.assertEqual(sum(w.values()), 65535)
        self.assertGreater(w["a"], w["b"])
        self.assertGreater(w["b"], w["c"])

    def test_all_zero_splits_evenly(self):
        w = scoring.to_yuma_weights({"a": 0.0, "b": 0.0, "c": 0.0})
        self.assertEqual(sum(w.values()), 65535)
        self.assertEqual(len(set(w.values())), 1)  # equal split (65535 = 3*21845)

    def test_empty(self):
        self.assertEqual(scoring.to_yuma_weights({}), {})

    def test_consensus_median(self):
        self.assertEqual(scoring.consensus_probability([0.2, 0.9, 0.5]), 0.5)
        self.assertEqual(scoring.consensus_probability([0.2, 0.8]), 0.5)


if __name__ == "__main__":
    unittest.main()
