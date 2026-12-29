"""Check durable claims, interrupted adapters and exclusive queue ownership."""

from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lab.discovery import stamp, utc_now
from lab.files import digest, encode, read_json
from lab.loop import Loop
from lab.workspace import Workspace
from tests.demo_worker import respond
from tests.test_discovery import PLAN


class LoopStorageTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.workspace = Workspace(Path(tmp.name))
        self.workspace.initialize("synthetic")
        self.queue = Loop(self.workspace)
        self.worker = self.workspace.study / "worker.py"
        self.worker.write_text("raise RuntimeError('fixture')", encoding="utf-8")
        self.plan = dict(PLAN, deadline_utc=stamp(utc_now() + timedelta(minutes=5)))

    def test_empty_until_started_and_durable_on_reopen(self):
        before = self.workspace.state_file.read_bytes()
        self.assertEqual(self.queue.status()["status"], "NOT_STARTED")
        self.assertFalse(self.queue.directory.exists())
        self.queue.start(self.plan)
        task = self.queue.claim()
        other = Loop(self.workspace)
        self.assertEqual(other.packet(), task)
        self.assertEqual(read_json(other.work / task["task_id"] / "task.json"), task)
        with self.assertRaises(ValueError):
            other.start(self.plan)
        other.submit(task["task_id"], respond(task))
        self.assertEqual(self.queue.status()["stage"], "expect")
        self.assertEqual(self.queue.history()["history"][0]["task_id"], task["task_id"])
        self.assertEqual(self.workspace.state_file.read_bytes(), before)

    def test_corrupt_queue_or_changed_plan_blocks_reads_and_writes(self):
        self.queue.start(self.plan)
        original = read_json(self.queue.state)
        for fault in ("envelope", "checksum", "identity", "plan"):
            with self.subTest(fault=fault):
                wrapper = {**original, "queue": dict(original["queue"])}
                if fault == "envelope":
                    del wrapper["sha256"]
                elif fault == "checksum":
                    wrapper["queue"]["candidate"] += 1
                else:
                    if fault == "identity":
                        wrapper["queue"]["study_id"] = "unrelated"
                    else:
                        wrapper["queue"]["plan"] = dict(self.plan, threshold=999)
                    wrapper["sha256"] = digest(encode(wrapper["queue"]))
                corrupted = encode(wrapper)
                self.queue.state.write_bytes(corrupted)
                for operation in (self.queue.status, self.queue.history, self.queue.claim):
                    with self.assertRaises(ValueError):
                        operation()
                self.assertEqual(self.queue.state.read_bytes(), corrupted)
                self.assertFalse(self.queue.work.exists())

    def test_stop_during_worker_preserves_claim_and_inspection(self):
        self.worker.write_text(
            "from pathlib import Path\n"
            "Path(__file__).with_name('STOP').touch()\n"
            "print('{}')\n", encoding="utf-8",
        )
        self.queue.start(self.plan)
        with self.assertRaisesRegex(ValueError, "STOP"):
            self.queue.run(self.worker)
        other = Loop(self.workspace)
        self.assertEqual(other.status()["status"], "STOPPED")
        pending = other.packet()
        self.assertFalse(other.runner.exists())
        self.assertEqual(other.history()["history"], [])
        with self.assertRaises(ValueError):
            other.submit(pending["task_id"], recovery="Worker idle")
        (other.study / "STOP").unlink()
        self.assertEqual(other.packet(), pending)
        self.assertEqual(other.status()["status"], "CLAIMED")

    def test_failed_program_requires_explicit_recovery(self):
        self.queue.start(self.plan)
        with self.assertRaisesRegex(ValueError, "interrupted"):
            self.queue.run(self.worker)
        other = Loop(self.workspace)
        pending = other.packet()
        self.assertEqual(pending["worker_sha256"], digest(self.worker.read_bytes()))
        self.assertFalse(other.runner.exists())
        self.assertFalse((other.study / ".writer").exists())
        with self.assertRaises(ValueError):
            other.run(self.worker)
        other.submit(pending["task_id"], recovery="Confirmed exit")
        retry = other.claim()
        self.assertNotEqual(pending["task_id"], retry["task_id"])
        self.assertEqual(retry["attempt"], 2)
        self.assertEqual(other.history()["history"][0]["recovery"], "Confirmed exit")

    def test_running_program_excludes_competitors(self):
        self.queue.start(self.plan)
        other = Loop(self.workspace)

        def inspect(script, task, **options):
            self.assertTrue(other.runner.is_file())
            self.assertEqual(other.packet(), task)
            with self.assertRaises(ValueError):
                other.run(self.worker)
            with self.assertRaises(ValueError):
                other.claim()
            with self.assertRaises(ValueError):
                other.submit(task["task_id"], recovery="Concurrent recovery")
            return respond(task)

        with patch("lab.loop.run_worker", inspect):
            self.queue.run(self.worker, steps=1)
        self.assertFalse(self.queue.runner.exists())
        self.assertEqual(other.claim()["stage"], "expect")

    def test_stale_runner_never_silently_released(self):
        self.queue.start(self.plan)
        self.queue.runner.write_bytes(b"stale")
        with self.assertRaises(ValueError):
            self.queue.run(self.worker)
        with self.assertRaises(ValueError):
            self.queue.claim()
        self.assertEqual(self.queue.status()["tasks_closed"], 0)
        self.assertEqual(self.queue.runner.read_bytes(), b"stale")

    def test_cannot_select_program_via_plan_or_inline_command(self):
        with self.assertRaises(ValueError):
            self.queue.start(dict(self.plan, worker=str(self.worker)))
        self.queue.start(self.plan)
        with self.assertRaises(ValueError):
            self.queue.run("python -c pass")
        self.assertFalse(self.queue.work.exists())
        self.assertEqual(self.queue.status()["status"], "READY")
