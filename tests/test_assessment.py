"""Check selection rules and generated evidence against independent expectations."""

import json
from pathlib import Path
import unittest

from lab.assessment import assess
from lab.files import encode
from lab.reporting import summary_text
from tests.demo_research import example


class AssessmentTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "objective": "Check simple boundaries", "benchmark": [0, 0],
            "periods_per_year": 2, "risk_free": 0, "target": 0,
            "metric": "max_drawdown", "direction": "minimize",
            "checks": [{"metric": "max_drawdown", "op": "<=", "limit": .25},
                       {"metric": "total_return", "op": ">=", "limit": 0}],
            "candidates": {"z": [1, -.25], "a": [1, -.25], "m": [-.125, 0]},
            "robustness": None,
        }

    def test_documented_example(self):
        guide = Path(__file__).resolve().parents[1] / "docs" / "ANALYSIS.md"
        sample = guide.read_text(encoding="utf-8").split("```json")[1].split("```")[0]
        rows = assess(json.loads(sample), "demo")["candidates"]
        self.assertEqual([(r["id"], r["status"]) for r in rows], [("A", "FAIL"), ("B", "PASS")])
        self.assertEqual(rows[0]["checks"][0]["status"], "FAIL")

    def test_blank_templates_and_no_execution_defaults(self):
        root = Path(__file__).resolve().parents[1] / "templates" / "discovery"
        for filename in ("analysis.json", "budget.json"):
            settings = json.loads((root / filename).read_bytes())
            for key, field in settings.items():
                if key == "robustness":
                    self.assertTrue(field and all(x is None for x in field.values()))
                else:
                    self.assertIn(field, (None, {}, []))
        with self.assertRaises(ValueError):
            assess(json.loads((root / "analysis.json").read_bytes()), "empty")

    def test_minimize_rank_ties_and_inclusive_limits(self):
        report = assess(self.config, "demo")
        self.assertEqual([(r["id"], r["status"]) for r in report["candidates"]],
                         [("m", "FAIL"), ("a", "PASS"), ("z", "PASS")])
        self.assertIn("total_return", report["candidates"][0]["reason"])
        self.assertIn("observed -0.125", summary_text(report))
        self.assertIsNone(report["robustness"])

    def test_missing_measurement_blocks_instead_of_rejecting(self):
        for metric in ("calmar", "sharpe", "sortino"):
            config = dict(self.config, candidates={"flat": [0, 0]},
                          checks=[{"metric": metric, "op": ">=", "limit": 0}])
            row = assess(config, "demo")["candidates"][0]
            self.assertEqual(row["status"], "BLOCKED")
            self.assertEqual(row["checks"][0]["status"], "UNAVAILABLE")
            self.assertIsNone(row["metrics"][metric])

    def test_reject_bad_inputs_and_disabled_diagnostics(self):
        for fields in (dict(metric="typo"), dict(metric="stressed_return"), dict(checks=[]),
                       dict(checks=[{"metric": "sharpe", "op": ">", "limit": 0}]),
                       dict(checks=[{"metric": "unknown", "op": ">=", "limit": 0}]),
                       dict(checks=[{"metric": "sharpe", "op": ">=", "limit": True}]),
                       dict(candidates={"a": [0]}), dict(candidates={"  ": [0, 0]}),
                       dict(direction="auto"), dict(candidates={}), dict(extra="ignored")):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                assess({**self.config, **fields}, "demo")

    def test_all_diagnostics_can_be_checked_against_the_same_panel(self):
        config, _ = example()
        config["checks"].extend([
            {"metric": "walk_forward_excess", "op": ">=", "limit": -1},
            {"metric": "pbo", "op": "<=", "limit": 1},
            {"metric": "drawdown_p95", "op": "<=", "limit": 1},
        ])
        previous = encode(config)
        report = assess(config, "demo")
        self.assertEqual(previous, encode(config))
        self.assertEqual(report["robustness"]["pbo"]["splits"], 20)
        self.assertEqual(len(report["robustness"]["walk_forward"]["windows"]), 6)
        self.assertEqual(report["candidates"][0]["status"], "FAIL")
        self.assertEqual(len(report["candidates"][0]["checks"]), 6)
        self.assertIn("Panel diagnostics", summary_text(report))
        for row in report["candidates"]:
            self.assertEqual(row["metrics"]["pbo"], report["robustness"]["pbo"]["probability"])
            self.assertEqual(row["metrics"]["drawdown_p95"],
                             report["robustness"]["candidates"][row["id"]]["drawdown_p95"])
        with self.assertRaisesRegex(ValueError, "Panel-wide"):
            assess(dict(config, metric="pbo"), "demo")
