"""Run the discovery commands in disposable checkouts with fictional inputs."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, UTC
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from tests.demo_worker import respond


WORKER = "study/work/worker.py"
STAGES = ("propose", "expect", "implement", "check", "evaluate", "review")


def write_json(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


def read_json(path):
    return json.loads(path.read_bytes())


class LoopCommandTests(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).resolve().parents[1]
        temporary = TemporaryDirectory(prefix="loop study ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        for folder in ("lab", "schemas", "templates"):
            shutil.copytree(source / folder, self.root / folder,
                            ignore=shutil.ignore_patterns("__pycache__"))
        self.study = self.root / "study"
        self.cli("init", "rehearsal")
        shutil.copyfile(source / "tests" / "demo_worker.py", self.root / WORKER)
        self.plan_path = self.study / "work" / "plan.json"
        self.plan = {
            "objective": "Verify synthetic values",
            "universe": "Manufactured numbers",
            "development_data": "Generated integers only",
            "benchmark": "Hand calculation",
            "constraints": "No market data",
            "metric": "Echoed number",
            "direction": "maximize",
            "threshold": 2,
            "max_candidates": 3,
            "max_retries": 1,
            "task_timeout_seconds": 60,
            "deadline_utc": (datetime.now(UTC) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }

    def command(self, *args):
        return subprocess.run(
            [sys.executable, "-B", "-m", "lab", *args],
            cwd=self.root, text=True, capture_output=True, timeout=45,
        )

    def cli(self, *args, blocked=False):
        response = self.command(*args)
        self.assertEqual(response.returncode, 1 if blocked else 0,
                         (args, response.stdout, response.stderr))
        self.assertNotIn("Traceback", response.stderr)
        return response.stderr if blocked else response.stdout

    def loop(self, *args):
        return json.loads(self.cli("loop", *args))

    def start(self, **options):
        write_json(self.plan_path, {**self.plan, **options})
        status = self.loop("start", "study/work/plan.json")
        self.assertEqual((status["status"], status["stage"]), ("READY", "propose"))

    def run_worker(self, *args):
        return self.loop("run", "--worker", WORKER, *args)

    def receipts(self):
        folder = self.study / "work" / "discovery"
        return [read_json(path) for path in folder.glob("*/demo_step.json")]

    def submit(self, task_id, result, blocked=False):
        path = "study/work/result.json"
        write_json(self.root / path, result)
        message = self.cli("loop", "submit", task_id, path, blocked=blocked)
        return None if blocked else json.loads(message)

    def test_no_defaults_or_automatic_start(self):
        self.assertEqual(self.loop("status")["status"], "NOT_STARTED")
        blank = read_json(self.root / "templates" / "discovery" / "plan.json")
        self.assertEqual(blank, dict.fromkeys(self.plan))
        for invalid in (blank, {**self.plan, "max_candidates": 0},
                        {**self.plan, "max_retries": True},
                        {**self.plan, "deadline_utc": "2001-01-01T00:00:00Z"}):
            write_json(self.plan_path, invalid)
            self.cli("loop", "start", "study/work/plan.json", blocked=True)
        self.start()
        self.cli("loop", "start", "study/work/plan.json", blocked=True)
        self.assertEqual(self.receipts(), [])
        self.assertEqual(read_json(self.study / "design" / "asset.json")["instruments"], [])
        self.assertIsNone(read_json(self.study / "design" / "strategy.json")["hypothesis"])

    def test_resume_reject_then_accept_at_threshold(self):
        self.start()
        first = self.run_worker("--steps", "1")
        self.assertEqual((first["status"], first["stage"]), ("READY", "expect"))
        self.assertEqual(len(self.receipts()), 1)
        # The plan was committed at start. Editing the source must not move the goal.
        write_json(self.plan_path, {**self.plan, "threshold": 1})
        final = self.run_worker()
        self.assertEqual((final["status"], final["candidate"]), ("FINALIST", 2))
        self.assertEqual((final["tasks_closed"], final["rejected"]), (12, 1))
        self.assertEqual(final["finalist"]["score"], 2)
        self.assertEqual(final["plan_sha256"], first["plan_sha256"])
        dashboard = self.study / "reports" / "loop.html"
        self.assertIn("FINALIST", dashboard.read_text(encoding="utf-8"))
        path = self.root / self.loop("report")["reports"]
        report = read_json(path / "report.json")
        self.assertEqual([row["status"] for row in report["candidates"]], ["FINALIST", "FAIL"])
        self.assertEqual(report["completed"], 2)
        self.assertIn("required >= 2", (path / "report.txt").read_text(encoding="utf-8"))
        history = self.loop("history")
        self.assertEqual(history["plan"], self.plan)
        self.assertEqual([row["stage"] for row in history["history"]], list(STAGES) * 2)
        receipts = self.receipts()
        self.assertEqual(len({item["task_id"] for item in receipts}), 12)
        for candidate in (1, 2):
            steps = [row for row in receipts if row["candidate"] == candidate]
            self.assertCountEqual([row["stage"] for row in steps], STAGES)
            inputs = {row["stage"]: row["input_names"] for row in steps}
            self.assertNotIn("expect", inputs["implement"])
            self.assertIn("expect", inputs["check"])
        self.assertEqual(self.run_worker()["status"], "FINALIST")
        self.cli("loop", "claim", blocked=True)
        self.assertEqual(len(self.receipts()), 12)
        self.assertEqual(read_json(self.study / "STATE.json")["revisions"], {})

    def test_minimize_exhausts_budget_without_selection(self):
        self.start(direction="minimize", threshold=0, max_candidates=1)
        self.assertEqual(self.run_worker()["status"], "EXHAUSTED")
        self.assertEqual(self.loop("status")["status"], "EXHAUSTED")
        self.assertEqual(len(self.receipts()), 6)

    def test_rewording_an_old_proposal_does_not_create_a_new_candidate(self):
        self.start()
        self.run_worker("--steps", "6")
        second = self.loop("claim")
        self.assertEqual((second["candidate"], second["stage"]), (2, "propose"))
        self.assertEqual(second["inputs"]["rejected"][0]["score"], 1)
        repeated = respond(second)
        repeated["parameters"]["value"] = 1
        self.submit(second["task_id"], repeated, blocked=True)
        self.assertEqual(self.loop("status")["task_id"], second["task_id"])
        self.assertEqual(self.submit(second["task_id"], respond(second))["stage"], "expect")

    def test_worker_failure_preserves_claim_for_reconciliation(self):
        self.start()
        (self.root / WORKER).write_text("raise SystemExit(4)\n", encoding="utf-8")
        self.cli("loop", "run", "--worker", WORKER, blocked=True)
        active = self.loop("status")
        self.assertEqual(active["status"], "CLAIMED")
        self.cli("loop", "claim", blocked=True)
        self.assertEqual(self.loop("status")["task_id"], active["task_id"])

    def test_competing_claims_and_stale_results(self):
        self.start()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(self.command, "loop", "claim") for _ in range(2)]
            replies = sorted((f.result() for f in futures), key=lambda r: r.returncode)
        self.assertEqual([r.returncode for r in replies], [0, 1], replies)
        self.assertNotIn("Traceback", replies[1].stderr)
        task = json.loads(replies[0].stdout)
        self.assertEqual(task["role"], "researcher")
        self.assertEqual(task["plan"], self.plan)
        self.assertEqual(self.loop("status")["task_id"], task["task_id"])
        self.assertEqual(self.loop("task"), task)
        folder = self.study / "work" / "discovery" / task["task_id"]
        self.assertEqual(read_json(folder / "task.json"), task)
        self.cli("loop", "run", "--worker", WORKER, blocked=True)
        self.submit(task["task_id"], {"score": 1}, blocked=True)
        self.assertEqual(self.loop("status")["status"], "CLAIMED")
        self.assertEqual(self.submit(task["task_id"], respond(task))["stage"], "expect")
        second = self.loop("claim")
        self.assertEqual(second["role"], "checker")
        self.submit(task["task_id"], respond(task), blocked=True)
        self.assertEqual(self.loop("status")["task_id"], second["task_id"])
        self.assertEqual(second["inputs"]["propose"], respond(task))
        self.assertEqual(self.submit(second["task_id"], respond(second))["stage"], "implement")

    def test_checker_retry_preserves_proposal_and_blind_expectation(self):
        self.start(threshold=1)
        self.assertEqual(self.run_worker("--steps", "3")["stage"], "check")
        task = self.loop("claim")
        self.submit(task["task_id"], {"verdict": "RETRY", "reason": "Recheck the echo."})
        self.assertEqual(self.run_worker()["status"], "FINALIST")
        receipts = self.receipts()
        self.assertEqual(Counter(row["stage"] for row in receipts), Counter(STAGES + ("implement",)))
        retry = next(row for row in receipts if row["stage"] == "implement" and row["attempt"] == 2)
        self.assertIn("feedback", retry["input_names"])
        self.assertIn("propose", retry["input_names"])
        self.assertNotIn("expect", retry["input_names"])

    def test_block_prevents_evaluation(self):
        self.start()
        self.run_worker("--steps", "3")
        task = self.loop("claim")
        status = self.submit(task["task_id"], {"verdict": "BLOCK", "reason": "No evidence."})
        self.assertEqual(status["status"], "BLOCKED")
        self.assertEqual(self.run_worker()["status"], "BLOCKED")
        self.assertCountEqual([row["stage"] for row in self.receipts()], STAGES[:3])

    def test_passing_score_still_requires_review(self):
        self.start(threshold=1, max_retries=0)
        self.assertEqual(self.run_worker("--steps", "5")["stage"], "review")
        task = self.loop("claim")
        self.assertEqual(task["inputs"]["evaluate"]["score"], 1)
        result = self.submit(task["task_id"], {"verdict": "RETRY", "reason": "Unverified input."})
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIsNone(result["finalist"])

    def test_stop_and_explicit_recovery_never_reuse_a_task(self):
        self.start(max_retries=1)
        task = self.loop("claim")
        marker = self.study / "STOP"
        marker.touch()
        self.assertEqual(self.loop("status")["status"], "STOPPED")
        self.submit(task["task_id"], respond(task), blocked=True)
        self.cli("loop", "recover", task["task_id"], "--reason", "Idle", blocked=True)
        marker.unlink()
        self.assertEqual(self.loop("status")["task_id"], task["task_id"])
        self.loop("recover", task["task_id"], "--reason", "Confirmed worker idle")
        retry = self.loop("claim")
        self.assertNotEqual(retry["task_id"], task["task_id"])
        self.assertEqual((retry["stage"], retry["attempt"]), ("propose", 2))
        self.submit(task["task_id"], respond(task), blocked=True)
        self.loop("recover", retry["task_id"], "--reason", "Second worker also idle")
        self.assertEqual(self.loop("status")["status"], "BLOCKED")
        self.assertEqual([r["recovery"] for r in self.loop("history")["history"]],
                         ["Confirmed worker idle", "Second worker also idle"])
