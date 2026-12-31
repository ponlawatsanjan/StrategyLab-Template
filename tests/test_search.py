"""Exercise unattended batches, durable progress and stop conditions offline."""

from datetime import timedelta
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lab.assessment import assess
from lab.discovery import instant, stamp, utc_now
from lab.files import digest, encode, read_json
from lab.search import search
from lab.workspace import Workspace


class SearchTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.workspace = Workspace(tmp.name)
        self.workspace.initialize("synthetic")
        self.study = self.workspace.study
        self.folder = self.study / "search"
        self.checkpoint = self.folder / "checkpoint.json"
        self.provider = self.study / "work" / "test provider.py"
        self.config = {
            "objective": "Exercise a synthetic search", "benchmark": [0] * 4,
            "periods_per_year": 4, "target": 0, "risk_free": 0,
            "metric": "total_return", "direction": "maximize",
            "checks": [{"metric": "max_drawdown", "op": "<=", "limit": .05}],
            # Reverse order ensures selection follows ID order rather than insertion order.
            "candidates": {"c": [.3] * 4, "b": [.01] * 4, "a": [.4, -.2, 0, 0]},
            "robustness": None,
        }
        self.budget = {
            "max_candidates": 3, "batch_size": 1, "timeout_seconds": 20,
            "deadline_utc": stamp(utc_now() + timedelta(minutes=5)),
        }

    def state(self):
        wrapper = read_json(self.checkpoint)
        self.assertEqual(wrapper["sha256"], digest(encode(wrapper["data"])))
        return wrapper["data"]

    def test_continuous_search_stops_at_first_passing_batch_and_preserves_evidence(self):
        report, saved = search(self.workspace, self.config, self.budget)
        self.assertEqual((report["status"], report["completed"]), ("FINALIST", 2))
        rows = {r["id"]: r for r in report["candidates"]}
        self.assertEqual({k: r["status"] for k, r in rows.items()}, {"a": "FAIL", "b": "FINALIST"})
        self.assertIn("max_drawdown", rows["a"]["reason"])
        self.assertGreater(rows["a"]["score"], rows["b"]["score"])
        state = self.state()
        self.assertEqual(set(state["panel"]), {"a", "b"})
        self.assertEqual([row["status"] for row in state["history"]], ["READY", "FINALIST"])
        self.assertEqual(state["plan_sha256"], digest((self.folder / "plan.json").read_bytes()))
        for event in state["history"]:
            path = self.study / event["report"]
            self.assertEqual(event["sha256"], digest((path / "report.json").read_bytes()))
            self.assertEqual(read_json(path / "report.json")["status"], event["status"])
        self.assertEqual(read_json(saved / "report.json"), report)
        self.assertEqual((saved / "dashboard.html").read_bytes(),
                         (self.study / "reports" / "search.html").read_bytes())
        self.assertIn("max_drawdown", (saved / "report.txt").read_text(encoding="utf-8"))
        with self.assertRaisesRegex(ValueError, "FINALIST"):
            search(self.workspace, self.config, self.budget)

    def test_one_step_then_resume_in_a_new_session(self):
        report, saved = search(self.workspace, self.config, self.budget, steps=1)
        self.assertEqual(report["status"], "READY")
        fresh = Workspace(self.study.parent)
        final, second = search(fresh, self.config, self.budget, steps=1)
        self.assertEqual((final["status"], final["batch"]), ("FINALIST", 2))
        self.assertNotEqual(saved, second)
        self.assertEqual(read_json(saved / "report.json"), report)

    def test_diagnostics_use_accumulated_panel_and_exhaust_partial_last_batch(self):
        self.budget["batch_size"] = 2
        self.config["robustness"] = {
            "train": 2, "test": 1, "gap": 0, "partitions": 2,
            "block": 1, "simulations": 12, "seed": 7, "cost_stress": .001,
        }
        self.config["checks"] = [{"metric": "stressed_return", "op": ">=", "limit": 10}]
        final, _ = search(self.workspace, self.config, self.budget)
        self.assertEqual((final["status"], final["batch"], final["completed"]), ("EXHAUSTED", 2, 3))
        self.assertEqual(set(final["robustness"]["candidates"]), {"a", "b", "c"})
        with self.assertRaisesRegex(ValueError, "EXHAUSTED"):
            search(self.workspace, self.config, self.budget)

    def test_missing_required_metric_prevents_selection(self):
        self.config["checks"] = [{"metric": "sharpe", "op": ">=", "limit": -10}]
        self.budget["batch_size"] = 2
        report, _ = search(self.workspace, self.config, self.budget)
        self.assertEqual(report["status"], "BLOCKED")
        self.assertEqual({r["status"] for r in report["candidates"]}, {"PASS", "BLOCKED"})

    def test_changed_plan_and_corrupt_checkpoint_cannot_resume(self):
        search(self.workspace, self.config, self.budget, steps=1)
        before = self.checkpoint.read_bytes()
        changes = [(dict(self.config, target=.01), self.budget),
                   (self.config, dict(self.budget, timeout_seconds=21))]
        for config, budget in changes:
            with self.assertRaisesRegex(ValueError, "changed"):
                search(self.workspace, config, budget)
            self.assertEqual(self.checkpoint.read_bytes(), before)
        wrapper = read_json(self.checkpoint)
        wrapper["data"]["panel"] = {}
        self.checkpoint.write_bytes(encode(wrapper))
        with self.assertRaisesRegex(ValueError, "integrity"):
            search(self.workspace, self.config, self.budget)

    def test_saved_plan_must_match_the_original_before_resuming(self):
        search(self.workspace, self.config, self.budget, steps=1)
        path = self.folder / "plan.json"
        edited = read_json(path)
        edited["analysis"]["checks"][0]["limit"] = .99
        path.write_bytes(encode(edited))
        with self.assertRaisesRegex(ValueError, "changed"):
            search(self.workspace, self.config, self.budget)
        self.assertEqual(self.state()["status"], "READY")
        self.assertEqual(len(self.state()["history"]), 1)

    def test_invalid_inputs_cannot_start(self):
        for series in ([], [.03] * 3, [True] * 4, [-1] * 4):
            candidates = {**self.config["candidates"], "c": series}
            with self.assertRaises(ValueError):
                search(self.workspace, dict(self.config, candidates=candidates), self.budget)
        self.assertFalse(self.folder.exists())
        for changes in (dict(batch_size=True), dict(batch_size=4), dict(max_candidates=2),
                        dict(timeout_seconds=0), dict(deadline_utc="invalid"), dict(extra=1),
                        dict(deadline_utc=stamp(utc_now() - timedelta(seconds=1)))):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                search(self.workspace, self.config, {**self.budget, **changes})
        for steps in (False, 0, -1, 1.5):
            with self.subTest(steps=steps), self.assertRaises(ValueError):
                search(self.workspace, self.config, self.budget, steps=steps)
        with self.assertRaises(ValueError):
            search(self.workspace, self.config, self.budget, provider=self.provider)
        with self.assertRaises(ValueError):
            search(self.workspace, dict(self.config, candidates={}), self.budget, provider=self.provider)
        self.assertFalse(self.folder.exists())

    def test_expired_resume_never_scores_the_next_candidate(self):
        search(self.workspace, self.config, self.budget, steps=1)
        with patch("lab.search.utc_now", return_value=instant(self.budget["deadline_utc"])):
            report, _ = search(self.workspace, self.config, self.budget)
        self.assertEqual((report["status"], report["completed"]), ("EXPIRED", 1))
        self.assertEqual(set(self.state()["panel"]), {"a"})

    def test_result_finished_at_deadline_cannot_qualify(self):
        self.budget["batch_size"] = 2
        with patch("lab.search.utc_now", return_value=utc_now()) as clock:
            def finish_late(config, study_id):
                result = assess(config, study_id)
                clock.return_value = instant(self.budget["deadline_utc"])
                return result

            with patch("lab.search.assessment.assess", side_effect=finish_late):
                report, _ = search(self.workspace, self.config, self.budget)
        self.assertEqual(report["status"], "EXPIRED")
        self.assertNotIn("FINALIST", [r["status"] for r in report["candidates"]])

    def test_local_provider_receives_feedback_and_remaining_budget(self):
        self.config["candidates"] = {}
        self.budget["batch_size"] = 2
        self.provider.write_text(
            'import json, sys\n'
            'task = json.load(sys.stdin)\n'
            'start = len(task["previous"])\n'
            'rate = .01 if start else -.1\n'
            'rows = {str(i + start): [rate] * task["observations"] for i in range(task["count"])}\n'
            'print(json.dumps({"candidates": rows}))\n', encoding="utf-8")
        report, _ = search(self.workspace, self.config, self.budget, self.provider)
        self.assertEqual((report["status"], report["completed"]), ("FINALIST", 3))
        self.assertEqual(report["provider_sha256"], digest(self.provider.read_bytes()))
        first, last = [read_json(self.folder / event["provider_folder"] / "task.json")
                       for event in self.state()["history"]]
        self.assertEqual((first["count"], first["previous"]), (2, []))
        self.assertEqual(last["count"], 1)
        self.assertEqual({row["id"] for row in last["previous"]}, {"0", "1"})
        self.assertTrue(all("max_drawdown" in row["reason"] for row in last["previous"]))

    def test_failed_provider_preserves_prior_results_and_cannot_replay(self):
        self.config["candidates"] = {}
        self.provider.write_text('print(\'{"candidates":{"a":[-0.1,0,0,0]}}\')', encoding="utf-8")
        report, _ = search(self.workspace, self.config, self.budget, self.provider)
        self.assertEqual((report["status"], report["completed"]), ("BLOCKED", 1))
        self.assertIn("fresh candidate IDs", report["reason"])
        with self.assertRaisesRegex(ValueError, "BLOCKED"):
            search(self.workspace, self.config, self.budget, self.provider)
        self.assertEqual(len(list(self.folder.glob("batch-*"))), 2)

    def test_provider_change_cannot_resume_original_plan(self):
        self.config["candidates"] = {}
        self.provider.write_text('print(\'{"candidates":{"a":[-0.1,0,0,0]}}\')', encoding="utf-8")
        search(self.workspace, self.config, self.budget, self.provider, steps=1)
        self.provider.write_text("raise RuntimeError()", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "changed"):
            search(self.workspace, self.config, self.budget, self.provider)
        self.assertEqual(len(list(self.folder.glob("batch-*"))), 1)

    def test_provider_crash_does_not_create_an_unearned_result(self):
        self.config["candidates"] = {}
        self.provider.write_text("raise SystemExit(17)", encoding="utf-8")
        report, saved = search(self.workspace, self.config, self.budget, self.provider)
        self.assertEqual((report["status"], report["completed"]), ("BLOCKED", 0))
        self.assertIn("17", report["reason"])
        self.assertFalse(report["candidates"])
        self.assertEqual(read_json(saved / "report.json"), report)

    def test_stop_before_start_and_during_provider_prevents_automatic_replay(self):
        stop = self.study.parent / "STOP"
        stop.touch()
        with self.assertRaisesRegex(ValueError, "STOP"):
            search(self.workspace, self.config, self.budget)
        self.assertFalse(self.folder.exists())
        stop.unlink()
        self.config["candidates"] = {}
        self.provider.write_text("pass", encoding="utf-8")
        stop = self.study / "STOP"

        def halt(*args, **kwargs):
            stop.touch()
            return {"candidates": {"example": [.02] * 4}}

        with patch("lab.search.run_worker", side_effect=halt) as worker:
            with self.assertRaisesRegex(ValueError, "STOP"):
                search(self.workspace, self.config, self.budget, self.provider)
            self.assertEqual(self.state()["status"], "INTERRUPTED")
            self.assertFalse((self.study / "reports").exists())
            stop.unlink()
            with self.assertRaisesRegex(ValueError, "INTERRUPTED"):
                search(self.workspace, self.config, self.budget, self.provider)
            worker.assert_called_once()
