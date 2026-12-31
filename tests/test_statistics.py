"""Hand calculations and failure cases for the paired-return engine."""

import json
import math
import unittest

from lab.statistics import measure


class StatisticsTests(unittest.TestCase):
    def test_growth_rates_and_sample_risk(self):
        # Equity 100 -> 110 -> 88 -> 110. Benchmark 100 -> 110 -> 110 -> 121.
        result = measure([.1, -.2, .25], [.1, 0, .1], 12, .01, .02)
        expected = {
            "observations": 3, "total_return": .10, "annualized_return": .4641,
            "benchmark_return": .21, "excess_return": -.11, "mean_return": .05,
            "worst_return": -.2, "best_return": .25, "positive_fraction": 2 / 3,
            "volatility": math.sqrt(.63), "downside_deviation": .44,
            "tracking_error": math.sqrt(.37), "information_ratio": -.2 / math.sqrt(.37),
            "sharpe": .48 / math.sqrt(.63), "sortino": .36 / .44,
            "calmar": .4641 / .2, "max_drawdown": .2, "drawdown_peak": 1,
            "drawdown_trough": 2, "drawdown_recovery": 3, "longest_underwater": 1,
            "var_95": .2, "expected_shortfall_95": .2,
        }
        self.assertEqual(set(result), set(expected))
        for key, value in expected.items():
            with self.subTest(key=key):
                self.assertAlmostEqual(result[key], value, places=12)

    def test_drawdown_from_initial_mark_and_unrecovered_second_loss(self):
        initial = measure([-.2, -.25, .1], [0] * 3, 3, 0, 0)
        self.assertAlmostEqual(initial["max_drawdown"], .4)
        self.assertEqual((initial["drawdown_peak"], initial["drawdown_trough"]), (0, 2))
        self.assertEqual(initial["longest_underwater"], 3)
        self.assertIsNone(initial["drawdown_recovery"])
        later = measure([-.2, .25, 0, -.3, 0, 0], [0] * 6, 6, 0, 0)
        self.assertEqual((later["drawdown_peak"], later["drawdown_trough"]), (3, 4))
        self.assertIsNone(later["drawdown_recovery"])

    def test_tail_loss_with_fractional_mass(self):
        # Worst 5% of 30 observations includes one loss and half of the next.
        loss = measure([-.16, -.07] + [0] * 28, [0] * 30, 1, 0, 0)
        self.assertAlmostEqual(loss["var_95"], .07)
        self.assertAlmostEqual(loss["expected_shortfall_95"], .13)
        gains = measure([.01] + [.02] * 19, [0] * 20, 20, 0, 0)
        self.assertAlmostEqual(gains["expected_shortfall_95"], -.01)

    def test_no_fabricated_ratios_or_sample_risk(self):
        one = measure([0], [0], 1, 0, 0)
        for key in ("volatility", "tracking_error", "information_ratio", "sharpe",
                    "sortino", "calmar", "drawdown_peak", "drawdown_trough", "drawdown_recovery"):
            self.assertIsNone(one[key], key)
        self.assertEqual(one["max_drawdown"], 0)
        flat = measure([.01] * 3, [0] * 3, 12, 0, 0)
        self.assertEqual(flat["volatility"], 0)
        self.assertIsNone(flat["sharpe"])
        paired = measure([.05, .04], [.03, .02], 2, 0, 0)
        self.assertEqual(paired["tracking_error"], 0)
        self.assertIsNone(paired["information_ratio"])

    def test_precision_and_numeric_limits(self):
        tiny = measure([1e-18, -2e-18], [0, 0], 2, 0, 0)
        self.assertTrue(math.isclose(tiny["total_return"], -1e-18))
        self.assertTrue(math.isclose(tiny["max_drawdown"], 2e-18))
        short = measure([-.1, 1], [0, 0], 10000, 0, 0)
        self.assertIsNone(short["annualized_return"])
        self.assertIsNone(short["calmar"])
        json.dumps(short, allow_nan=False)
        with self.assertRaises(ValueError):
            measure([1e200, 1e200], [0, 0], 1, 0, 0)

    def test_reject_invalid_data_without_dropping_periods(self):
        for bad in (None, True, "0", -1, -1.1, math.nan, math.inf, -math.inf, 10 ** 500):
            for position in (0, 1, 3, 4):
                args = [[0], [0], 1, 0, 0]
                args[position] = [bad] if position < 2 else bad
                with self.subTest(position=position, bad=bad), self.assertRaises(ValueError):
                    measure(*args)
        for periods in (True, None, 0, 1.1, -1, 10 ** 500):
            with self.subTest(periods=periods), self.assertRaises(ValueError):
                measure([0], [0], periods, 0, 0)
        for r, b in (([], []), (None, [0]), ([0], "0"), ([0, 1], [0])):
            with self.subTest(r=r, b=b), self.assertRaises(ValueError):
                measure(r, b, 1, 0, 0)
