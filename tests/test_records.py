"""Run history and claim checks. All workspace writes use a temporary study."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lab.records import validate_record
from lab.workspace import Workspace
from tests.samples import portfolio


def record(**changes):
    return {
        "run_id": "first", "trial_id": "trial", "retry_of": None,
        "revision": 1, "dataset_id": "sample", "prior_exposure": "KNOWN",
        "outcome": "COMPLETED", "review": "SELF_REVIEWED", "claim": "NONE",
        **changes,
    }


class RecordTests(unittest.TestCase):
    def test_ids_are_portable_across_case_sensitive_filesystems(self):
        for key in ("run_id", "trial_id", "dataset_id"):
            candidate = record(run_id="next", retry_of="first")
            candidate[key] = record()[key].upper()
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "case"):
                validate_record(candidate, [record()], {"1"})

    def test_exact_fields_ids_and_choices(self):
        incomplete = record()
        del incomplete["claim"]
        for bad in (
            None, [], incomplete, record(extra="unknown"),
            record(run_id="../outside"), record(trial_id=""), record(dataset_id="NUL"),
            record(outcome=""), record(prior_exposure=None), record(review=True),
            record(claim="SUCCESS"), record(retry_of="missing"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_record(bad, [], {"1"})

    def test_retry_must_use_last_attempt_and_same_revision(self):
        previous = [
            record(outcome="FAILED"),
            record(run_id="second", retry_of="first", outcome="INTERRUPTED"),
            record(run_id="other", trial_id="different"),
        ]
        for link, revision in ((None, 1), ("first", 1), ("other", 1), ("second", 2)):
            with self.subTest(link=link, revision=revision), self.assertRaises(ValueError):
                validate_record(record(run_id="next", retry_of=link, revision=revision),
                                previous, {"1", "2"})
        validate_record(record(run_id="next", retry_of="second"), previous, {"1", "2"})

    def test_independence_and_unseen_claims_have_distinct_requirements(self):
        independent = record(review="INDEPENDENT", claim="INDEPENDENT_REVIEW")
        unseen = dict(independent, prior_exposure="UNSEEN", claim="UNSEEN_VALIDATION")
        for valid in (record(), independent, unseen):
            validate_record(valid, [], {"1"})
        for claim in (independent, unseen):
            for review in ("PENDING", "SELF_REVIEWED", "CROSS_CHECK"):
                with self.subTest(review=review, claim=claim), self.assertRaises(ValueError):
                    validate_record(dict(claim, review=review), [], {"1"})
            for outcome in ("FAILED", "INTERRUPTED"):
                with self.subTest(outcome=outcome, claim=claim), self.assertRaises(ValueError):
                    validate_record(dict(claim, outcome=outcome), [], {"1"})
        for exposure in ("UNKNOWN", "KNOWN"):
            with self.subTest(exposure=exposure), self.assertRaises(ValueError):
                validate_record(dict(unseen, prior_exposure=exposure), [], {"1"})


class WorkspaceRecordTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = Workspace(Path(tmp.name).resolve())
        docs = portfolio()
        self.ws.initialize(docs["identity"]["study_id"])
        for name, content in docs.items():
            path = self.ws.study / "design" / f"{name}.json"
            path.write_text(json.dumps(content), encoding="utf-8")
        self.ws.freeze()

    def assert_refused(self, metadata):
        def contents():
            return (self.ws.state_file.read_bytes(),
                    {p.name: p.read_bytes() for p in self.ws.index.iterdir()})

        before = contents()
        with self.assertRaises(ValueError):
            self.ws.record(metadata)
        self.assertEqual(contents(), before)
        self.assertFalse((self.ws.study / ".writer").exists())

    def test_no_overwrite_and_full_attempt_history(self):
        attempts = [
            record(outcome="FAILED"),
            record(run_id="second", retry_of="first", outcome="INTERRUPTED"),
            record(run_id="final", retry_of="second"),
        ]
        for attempt in attempts:
            self.assertEqual(self.ws.record(attempt), attempt["run_id"])
        self.assert_refused(record(trial_id="different"))
        self.assert_refused(record(run_id="fourth", retry_of="first"))
        _, state, _ = self.ws.inspect()
        actual = [json.loads((self.ws.index / f"{row['id']}.json").read_bytes())
                  for row in state["runs"]]
        self.assertEqual(actual, attempts)

    def test_interrupted_run_still_counts_as_prior_exposure(self):
        self.ws.record(record(outcome="INTERRUPTED", prior_exposure="UNSEEN"))
        next_run = record(run_id="next", trial_id="different", prior_exposure="UNSEEN",
                          review="INDEPENDENT", claim="UNSEEN_VALIDATION")
        self.assert_refused(next_run)
        self.ws.record(dict(next_run, dataset_id="fresh"))
        self.assertEqual(len(self.ws.inspect()[1]["runs"]), 2)

    def test_invalid_unknown_or_modified_revision(self):
        for revision in (0, 2, "1", None, True, 1.0):
            with self.subTest(revision=revision):
                self.assert_refused(record(revision=revision))
        path = self.ws.snapshots / "1" / "design" / "strategy.json"
        path.write_bytes(path.read_bytes() + b" ")
        self.assert_refused(record())

    def test_modified_metadata_blocks_inspection_and_append(self):
        self.ws.record(record())
        path = self.ws.index / "first.json"
        path.write_text(json.dumps(record(outcome="FAILED")), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.ws.inspect()
        self.assert_refused(record(run_id="next", retry_of="first"))

    def test_interrupted_index_update_cannot_be_silently_accepted(self):
        with patch("lab.workspace.replace_json", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.ws.record(record())
        self.assertEqual(self.ws.state()["runs"], [])
        self.assertEqual(json.loads((self.ws.index / "first.json").read_bytes()), record())
        with self.assertRaises(ValueError):
            self.ws.inspect()
        self.assert_refused(record(run_id="next"))

    def test_stop_preserves_read_access_and_blocks_recording(self):
        for folder in (self.ws.study, self.ws.study.parent):
            with self.subTest(folder=folder.name):
                marker = folder / "STOP"
                marker.touch()
                self.assert_refused(record())
                self.assertEqual(self.ws.inspect()[1]["runs"], [])
                marker.unlink()
        self.assertEqual(self.ws.record(record()), "first")
