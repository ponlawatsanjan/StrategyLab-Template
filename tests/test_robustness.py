"""Hand-worked development paths. No instrument or strategy is assumed."""

from copy import deepcopy
import json
import unittest

from lab.robustness import analyze, validate_settings


SETTINGS = dict(train=2, test=2, gap=0, block=2, simulations=40, seed=11,
                partitions=2, cost_stress=0)
PANEL = {"one": [0.1, -0.1, 0.1, -0.1], "two": [0.0] * 4}


def run(panel=PANEL, benchmark=None, **changes):
    if benchmark is None:
        benchmark = [0.0] * len(next(iter(panel.values())))
    return analyze(panel, benchmark, {**SETTINGS, **changes})


class RobustnessTests(unittest.TestCase):
    def test_walk_respects_gap_stitches_drawdown_and_reports_short_tail(self):
        panel = {"a": [0.1, 0.1, -0.5, 0.2, -0.1, 0, 0, 10],
                 "b": [0, 0, 0.1, 0.2, 0, -0.2, 0.1, 0]}
        bench = [0.1, 0.1, 0.1, 0, 0.1, 0, -0.1, 0]
        walk = run(panel, bench, gap=1)["walk_forward"]
        self.assertEqual(walk["unused_tail"], 1)
        self.assertEqual(walk["observations"], 4)
        self.assertAlmostEqual(walk["total_return"], -0.0496)
        self.assertAlmostEqual(walk["benchmark_return"], -0.01)
        self.assertAlmostEqual(walk["excess_return"], -0.0396)
        self.assertAlmostEqual(walk["max_drawdown"], 0.28)
        self.assertEqual([(w["selected"], w["train_start"], w["train_end"],
                           w["test_start"], w["test_end"]) for w in walk["windows"]],
                         [("a", 0, 2, 3, 5), ("b", 2, 4, 5, 7)])
        # Changing a gap observation and every future value cannot change the first pick.
        panel["b"][2:] = [0.8] * 6
        self.assertEqual(run(panel, bench, gap=1)["walk_forward"]["windows"][0]["selected"], "a")

    def test_walk_ranks_compounded_not_arithmetic_and_counts_first_loss(self):
        panel = {"a": [1, -0.6, 0, 0], "b": [0, 0, -0.2, 0]}
        walk = run(panel)["walk_forward"]
        self.assertEqual(walk["windows"][0]["selected"], "b")
        self.assertAlmostEqual(walk["max_drawdown"], 0.2)

    def test_paired_bootstrap_wraps_blocks_and_keeps_each_variant_aligned(self):
        reference = [0, 0, 0.05, 0.1]
        panel = {"copy": reference, "declining": [0, 0.4, 0.2, -0.1]}
        metrics = run(panel, reference, simulations=1)["candidates"]
        # Seed 11 draws starts 3,3. The resampled path takes positions 3,0,3,0.
        self.assertAlmostEqual(metrics["declining"]["excess_p05"], 0.9**2 - 1.1**2)
        self.assertAlmostEqual(metrics["declining"]["drawdown_p95"], 1 - 0.9**2)
        for key in ("excess_p05", "excess_p50", "excess_p95"):
            self.assertEqual(run(panel, reference)["candidates"]["copy"][key], 0)

    def test_seeded_results_and_ties_are_independent_of_mapping_order(self):
        panel = {"z": [0, 0, 0.2, -0.3], "a": [0, 0, 0.1, -0.1]}
        original = deepcopy(panel)
        report = run(panel)
        self.assertEqual(panel, original)
        self.assertEqual(report, run(dict(reversed(list(panel.items())))))
        self.assertEqual(report["walk_forward"]["windows"][0]["selected"], "a")
        self.assertNotEqual(report["candidates"], run(panel, seed=7)["candidates"])
        json.dumps(report, allow_nan=False)

    def test_stress_and_predeclared_variant_sensitivity(self):
        report = run(cost_stress=0.01)
        b = report["candidates"]["two"]
        self.assertAlmostEqual(b["stressed_return"], 0.99**4 - 1)
        self.assertAlmostEqual(b["cost_drag"], 1 - 0.99**4)
        spread = report["sensitivity"]
        self.assertAlmostEqual(spread["min_return"], 0.99**2 - 1)
        self.assertAlmostEqual(spread["max_return"], 0)
        self.assertAlmostEqual(spread["median_return"], (0.99**2 - 1) / 2)
        self.assertAlmostEqual(b["return_vs_panel_median"], (1 - 0.99**2) / 2)
        self.assertEqual(spread["fraction_above_benchmark"], 0)

    def test_symmetric_splits_rank_training_winner_on_the_complement(self):
        panel = {"a": [0.1, 0.1, 0.1, -0.1], "b": [0] * 4}
        pbo = run(panel, partitions=4)["pbo"]
        self.assertEqual(pbo["splits"], 6)
        self.assertEqual(pbo["below_median"], 6)
        self.assertEqual(pbo["probability"], 1)
        panel["a"][-1] = 0.1
        self.assertEqual(run(panel, partitions=4)["pbo"]["probability"], 0)

    def test_median_rank_ties_and_undefined_pbo(self):
        panel = {"a": [0.1, 0.1, 0, 0], "b": [0, 0, 0.1, 0.1], "c": [-0.1] * 4}
        pbo = run(panel)["pbo"]
        self.assertEqual((pbo["at_median"], pbo["below_median"]), (2, 0))
        panel["c"] = [0.1] * 4
        pbo = run(panel)["pbo"]
        self.assertEqual((pbo["tied_train"], pbo["below_median"]), (2, 2))
        same = run({"a": [0] * 4, "b": [0] * 4})["pbo"]
        self.assertIsNone(same["probability"])
        self.assertEqual(same["flat_test"], same["splits"])

    def test_invalid_inputs_and_unsafe_work_sizes_are_refused(self):
        for changes in ({"train": 0}, {"test": -1}, {"gap": 1}, {"simulations": True},
                        {"block": 4}, {"seed": -1}, {"unknown": 1}, {"partitions": 3},
                        {"partitions": 6}, {"cost_stress": -0.5}, {"cost_stress": 0.9}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                run(**changes)
        for bad in (True, float("inf"), float("nan"), "0", None, -1, 10**400):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                run(benchmark=[bad, 0, 0, 0])
        for panel in ({"one": [0] * 4}, {" ": [0] * 4, **PANEL}, {"bad": [], **PANEL},
                      {"big": [1e300] * 4, **PANEL}):
            with self.subTest(panel=panel), self.assertRaises(ValueError):
                run(panel)
        with self.assertRaisesRegex(ValueError, "work limits"):
            validate_settings(SETTINGS, 20_000, 45)
        with self.assertRaisesRegex(ValueError, "work limits"):
            validate_settings(dict(SETTINGS, train=2000), 4000, 20)
