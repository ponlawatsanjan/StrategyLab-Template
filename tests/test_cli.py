"""Exercise the documented commands in disposable, independent project copies."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from tests.samples import portfolio
from tests.demo_research import example


class CommandTests(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).resolve().parents[1]
        tmp = TemporaryDirectory(prefix="lab test ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for name in ("lab", "schemas", "templates"):
            shutil.copytree(source / name, self.root / name, ignore=shutil.ignore_patterns("__pycache__"))
        self.study = self.root / "study"

    def cli(self, *args, blocked=False):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "lab", *args],
            cwd=self.root,
            text=True,
            capture_output=True,
            timeout=30,
        )
        message = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1 if blocked else 0, message)
        if blocked:
            self.assertIn("Blocked:", result.stderr, message)
        return message

    def test_blank_and_partial_study(self):
        self.assertEqual(self.cli("--version").strip(), "latest")
        self.assertIn("UNCONFIGURED", self.cli("status"))
        self.assertIn("Structure valid", self.cli("check"))
        self.assertIn("asset.json.instruments", self.cli("check", "--ready", blocked=True))
        self.cli("init", "../outside", blocked=True)
        self.assertFalse(self.study.exists())
        self.assertIn("DRAFT", self.cli("init", "first"))
        original = (self.study / "STATE.json").read_bytes()
        self.cli("init", "replacement", blocked=True)
        self.assertIn("strategy.json", self.cli("freeze", blocked=True))
        self.assertEqual((self.study / "STATE.json").read_bytes(), original)
        self.assertEqual(list((self.study / "snapshots").iterdir()), [])

    def test_analysis_and_continuous_search_keep_design_empty(self):
        self.cli("init", "demo")
        paths = list((self.study / "design").glob("*.json")) + [self.study / "STATE.json"]
        before = [path.read_bytes() for path in paths]
        config, budget = example()
        for name, content in (("analysis", config), ("budget", budget)):
            (self.study / f"{name}.json").write_text(json.dumps(content), encoding="utf-8")
        result = json.loads(self.cli("analyze", "study/analysis.json"))
        self.assertEqual(result["status"], "COMPLETE")
        bundle = self.root / result["reports"]
        self.assertEqual({p.name for p in bundle.iterdir()},
                         {"dashboard.html", "report.txt", "report.json"})
        self.assertTrue((self.study / "reports" / "analysis.html").exists())
        args = ("search", "study/analysis.json", "--budget", "study/budget.json")
        self.assertEqual(json.loads(self.cli(*args, "--steps", "1"))["status"], "READY")
        self.assertEqual(json.loads(self.cli(*args))["status"], "FINALIST")
        self.assertIn("FINALIST", self.cli(*args, blocked=True))
        self.assertEqual(before, [p.read_bytes() for p in paths])
        self.assertEqual(json.loads(self.cli("loop", "status"))["status"], "NOT_STARTED")

    def test_snapshot_and_run_survive_new_revision(self):
        templates = self.root / "templates" / "design"
        blank = {file.name: file.read_bytes() for file in templates.glob("*.json")}
        docs = portfolio()
        self.cli("init", docs["identity"]["study_id"])
        design = self.study / "design"
        for key, doc in docs.items():
            (design / f"{key}.json").write_text(json.dumps(doc), encoding="utf-8")

        self.assertIn("READY", self.cli("check", "--ready"))
        self.assertIn("Frozen revision 1", self.cli("freeze"))
        self.assertIn("FROZEN", self.cli("status"))
        record = dict(
            run_id="attempt_one", trial_id="case_one", revision=1, retry_of=None,
            dataset_id="fabricated", prior_exposure="KNOWN", outcome="FAILED",
            review="SELF_REVIEWED", claim="NONE",
        )
        (self.root / "run.json").write_text(json.dumps(record), encoding="utf-8")
        self.assertIn("attempt_one", self.cli("record", "run.json"))

        docs["experiment"]["sensitivity"] = "Delay a further session"
        (design / "experiment.json").write_text(json.dumps(docs["experiment"]), encoding="utf-8")
        self.assertIn("DRAFT", self.cli("status"))
        docs["identity"]["revision"] = 2
        (design / "identity.json").write_text(json.dumps(docs["identity"]), encoding="utf-8")
        self.assertIn("Frozen revision 2", self.cli("freeze"))
        for revision in ("1", "2"):
            self.assertIn(f"Verified revision {revision}", self.cli("verify", revision))
        stored = self.study / "runs" / "index" / "attempt_one.json"
        self.assertEqual(json.loads(stored.read_bytes()), record)
        self.assertEqual({file.name: file.read_bytes() for file in templates.glob("*.json")}, blank)

    def test_invalid_json_reports_the_file(self):
        self.cli("init", "partial")
        path = self.study / "design" / "asset.json"
        path.write_text('{"instruments": [], "instruments": []}', encoding="utf-8")
        error = self.cli("check", blocked=True)
        self.assertIn("asset.json", error)
        self.assertIn("duplicate key", error)
