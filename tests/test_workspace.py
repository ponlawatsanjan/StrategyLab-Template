"""Exercise the same on-disk operations used by the offline CLI."""

from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lab.files import digest, encode, read_json, writer
from lab.workspace import Workspace
from tests.samples import contract, portfolio


@contextmanager
def prepared(factory=portfolio):
    with TemporaryDirectory() as root:
        study = Workspace(root)
        docs = factory()
        study.initialize(docs["identity"]["study_id"])
        for name, value in docs.items():
            (study.study / "design" / f"{name}.json").write_bytes(encode(value))
        yield study


class WorkspaceTests(unittest.TestCase):
    def test_normalize_checkout_before_checking_descendants(self):
        with TemporaryDirectory() as root:
            nested = Path(root) / "nested"
            nested.mkdir()
            workspace = Workspace(nested / "..")
            self.assertEqual(workspace.study.parent, Path(root).resolve())
            workspace.initialize("draft")
            self.assertEqual(workspace.inspect()[0], "DRAFT")

    def test_clean_study_and_no_overwrite(self):
        with TemporaryDirectory() as root:
            study = Workspace(root)
            self.assertEqual(study.inspect()[0], "UNCONFIGURED")
            for invalid in ("../study", "con", "x/y", "", "file.ext"):
                with self.assertRaises(ValueError):
                    study.initialize(invalid)
            self.assertFalse(study.exists())
            study.initialize("new_project")
            self.assertEqual(study.inspect()[0], "DRAFT")
            before = study.state()
            self.assertEqual(before["revisions"], {})
            self.assertEqual(before["runs"], [])
            with self.assertRaises(ValueError):
                study.initialize("other")
            with self.assertRaises(ValueError):
                study.freeze()
            self.assertEqual(study.state(), before)

    def test_frozen_files_survive_edits(self):
        for factory in (portfolio, contract):
            with self.subTest(factory=factory.__name__), prepared(factory) as study:
                self.assertEqual(study.inspect()[0], "READY")
                revision, checksum = study.freeze()
                first = study.snapshots / "1"
                self.assertEqual(revision, 1)
                self.assertEqual(checksum, digest((first / "manifest.json").read_bytes()))
                self.assertEqual(study.inspect()[0], "FROZEN")
                path = study.study / "design" / "strategy.json"
                saved = read_json(path)
                path.write_bytes(b"{")
                self.assertEqual(len(study.verify(1)["files"]), 8)
                saved["hypothesis"] = "Another idea"
                path.write_bytes(encode(saved))
                self.assertEqual(study.inspect()[0], "DRAFT")
                with self.assertRaises(ValueError):
                    study.freeze()
                ident = path.with_name("identity.json")
                ident.write_bytes(encode({**read_json(ident), "revision": 2}))
                self.assertEqual(study.freeze()[0], 2)
                self.assertNotEqual(study.verify(1)["files"], study.verify(2)["files"])
                self.assertEqual(study.state()["revisions"]["1"], checksum)

    def test_snapshot_inventory_and_integrity(self):
        changes = [
            ("design/strategy.json", "edit"),
            ("design/venue.json", "remove"),
            ("design/unexpected.json", "new"),
            ("manifest.json", "edit"),
            ("unexpected.txt", "new"),
        ]
        for path, action in changes:
            with self.subTest(path=path), prepared() as study:
                study.freeze()
                target = study.snapshots / "1" / path
                if action == "remove":
                    target.unlink()
                elif action == "edit":
                    target.write_bytes(target.read_bytes() + b" ")
                else:
                    target.touch()
                with self.assertRaises(ValueError):
                    study.verify(1)
                with self.assertRaises(ValueError):
                    study.inspect()

    def test_wrong_study_and_strict_json(self):
        with prepared() as study:
            path = study.study / "design" / "identity.json"
            saved = read_json(path)
            samples = [
                encode({**saved, "study_id": "other"}),
                b'{"a":1,"a":2}', b'{"numbers":[NaN]}', b'{"x":Infinity}',
                b'{"x":1e600}', b'{"x":-Infinity}', b'\xff',
            ]
            for sample in samples:
                with self.subTest(sample=sample):
                    path.write_bytes(sample)
                    with self.assertRaises(ValueError):
                        study.freeze()
            self.assertFalse(any(study.snapshots.iterdir()))

    def test_stop_and_single_writer(self):
        with prepared() as study:
            for parent in (study.study.parent, study.study):
                marker = parent / "STOP"
                marker.touch()
                with self.assertRaisesRegex(ValueError, "STOP"):
                    study.freeze()
                self.assertEqual(study.inspect()[0], "READY")
                marker.unlink()
            with writer(study.study):
                with self.assertRaisesRegex(ValueError, "Writer lock"):
                    study.freeze()
            study.freeze()
            (study.study / "STOP").touch()
            self.assertEqual(study.verify(1)["revision"], 1)

    def test_path_and_id_safety(self):
        with prepared() as study:
            study.freeze()
            for revision in ("..", "../design", 0, "01", 2):
                with self.assertRaises(ValueError):
                    study.verify(revision)
            original = study.study / "design" / "asset.json"
            moved = study.study / "copy.json"
            original.rename(moved)
            try:
                original.symlink_to(moved)
            except (OSError, NotImplementedError):
                # Windows may require elevated permissions to create a link.
                with self.assertRaises(ValueError):
                    study.inspect()
            else:
                with self.assertRaisesRegex(ValueError, "Linked"):
                    study.inspect()

    def test_partial_commit_blocks_following_writes(self):
        with prepared() as study:
            (study.snapshots / "1").mkdir()
            with self.assertRaisesRegex(ValueError, "unexpected"):
                study.freeze()
            self.assertEqual(study.state()["revisions"], {})
