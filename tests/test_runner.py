"""Synthetic subprocess checks for the opt-in worker protocol."""

from contextlib import chdir
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lab.runner import MAX_BYTES, WorkerError, run_worker


class WorkerTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="local worker ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root / "task output"
        self.out.mkdir()
        self.script = self.root / "script & adapter.py"

    def invoke(self, body, **overrides):
        self.script.write_text(body, encoding="utf-8")
        options = dict(script=self.script, task={}, folder=self.out, timeout=10,
                       stopped=lambda: False)
        return run_worker(**{**options, **overrides})

    def test_json_exchange_in_private_folder(self):
        # Script paths are interpreted relative to the caller. Task fields
        # cannot choose another script, interpreter or output directory.
        other = self.root / "other.py"
        other.write_text("raise SystemExit(99)", encoding="utf-8")
        task = {"script": str(other), "folder": str(self.root), "note": "Δ"}
        with chdir(self.root):
            result = self.invoke(
                "import json, sys\n"
                "from pathlib import Path\n"
                "assert sys.dont_write_bytecode\n"
                "task = json.load(sys.stdin)\n"
                "Path('artifact').write_text('ok', encoding='utf-8')\n"
                "print(json.dumps(task, ensure_ascii=False))\n",
                task=task, script=Path(self.script.name),
            )
        self.assertEqual(result, task)
        self.assertTrue((self.out / "artifact").is_file())
        self.assertFalse((self.root / "artifact").exists())

    def test_bad_settings_never_launch(self):
        with patch("lab.runner.subprocess.Popen") as launch:
            for options in (
                {"script": self.root / "absent.py"}, {"script": self.root}, {"script": None},
                {"folder": None}, {"folder": self.root / "missing"},
                {"timeout": 10**500},
                {"timeout": 0}, {"timeout": -1}, {"timeout": True},
                {"timeout": float("nan")}, {"timeout": float("inf")},
                {"task": []}, {"task": {"bad": float("inf")}},
                {"task": {"oversized": "x" * MAX_BYTES}}, {"stopped": lambda: True},
            ):
                with self.subTest(field=next(iter(options))), self.assertRaises(WorkerError):
                    self.invoke("print('{}')", **options)
            launch.assert_not_called()

    def test_failed_worker_does_not_print_private_details(self):
        with self.assertRaisesRegex(WorkerError, "code 7") as failed:
            self.invoke(
                "import sys\n"
                "print('private stdout')\n"
                "print('private stderr', file=sys.stderr)\n"
                "raise SystemExit(7)"
            )
        self.assertNotIn("private", str(failed.exception))

    def test_only_one_strict_object(self):
        for raw in (b"", b"[]", b"{}{}", b"\xff", b'{"x":NaN}',
                    b'{"private":1,"private":2}'):
            with self.subTest(raw=raw), self.assertRaises(WorkerError) as bad:
                self.invoke(f"import sys\nsys.stdout.buffer.write({raw!r})")
            self.assertNotIn("private", str(bad.exception))

    def test_excessive_output_is_rejected(self):
        with self.assertRaisesRegex(WorkerError, "1 MiB"):
            self.invoke(f"print(' ' * {MAX_BYTES} + '{{}}')")

    def test_stop_and_timeout_reap_direct_process(self):
        original = subprocess.Popen
        for mode in ("stop", "timeout"):
            processes = []

            def launch(*args, **kwargs):
                processes.append(original(*args, **kwargs))
                return processes[-1]

            marker = self.out / mode
            with self.subTest(mode=mode), patch("lab.runner.subprocess.Popen", launch):
                with self.assertRaisesRegex(WorkerError, "STOP" if mode == "stop" else "timed out"):
                    self.invoke(
                        f"import time\nfrom pathlib import Path\nPath('{mode}').touch()\n"
                        "time.sleep(30)",
                        stopped=lambda: mode == "stop" and marker.exists(),
                        timeout=10 if mode == "stop" else 0.2,
                    )
            self.assertEqual(len(processes), 1)
            self.assertIsNotNone(processes[0].returncode)
