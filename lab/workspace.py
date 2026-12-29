"""One editable study with immutable design snapshots and an optional run index."""

from datetime import datetime, timezone
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from . import __version__
from .contracts import NAMES, valid_id, validate
from .files import (check_stop, decode, digest, encode, exact, local, read_json,
                    replace_json, writer)
from .records import validate_record

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates" / "design"


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_design(folder):
    exact(folder, [f"{name}.json" for name in NAMES])
    data, documents = {}, {}
    for name in NAMES:
        path = local(folder / f"{name}.json")
        data[path.name] = path.read_bytes()
        documents[name] = decode(data[path.name], path.name)
    errors, missing = validate(documents)
    if errors:
        raise ValueError("\n".join(errors))
    return data, documents, missing


def blank():
    _, docs, missing = _read_design(TEMPLATES)
    for name, obj in docs.items():
        for key, value in obj.items():
            if key not in ("schema_version", "authority") and value not in (None, [], {}):
                raise ValueError(f"Template contains a default at {name}.json.{key}")
    return docs, missing


def _hashes(files):
    return {name: digest(data) for name, data in files.items()}


def _require_digest(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("Invalid digest in STATE.json")


class Workspace:
    def __init__(self, root=ROOT):
        # Resolve the trusted root once, including shortened Windows temp paths.
        # Keep all study-relative paths unresolved until local() checks them.
        self.study = Path(root).resolve() / "study"
        self.state_file = self.study / "STATE.json"
        self.snapshots = self.study / "snapshots"
        self.index = self.study / "runs" / "index"

    def exists(self):
        return os.path.lexists(self.study)

    def initialize(self, name):
        if not valid_id(name):
            raise ValueError("Use a short study ID starting with a letter. See START_HERE.md.")
        check_stop(self.study)
        if self.exists():
            raise ValueError("study/ already exists. Initialization never replaces a study.")
        docs, _ = blank()
        docs["identity"]["study_id"] = name
        state = {"format": 1, "study_id": name, "revisions": {}, "runs": []}
        with TemporaryDirectory(prefix=".study-", dir=self.study.parent) as tmp:
            staging = Path(tmp)
            for subdir in ("design", "work", "tasks", "runs/index", "reviews", "snapshots"):
                (staging / subdir).mkdir(parents=True)
            for key, doc in docs.items():
                (staging / "design" / f"{key}.json").write_bytes(encode(doc))
            (staging / "STATE.json").write_bytes(encode(state))
            (staging / "WORKLOG.md").write_bytes(
                f"# Study log\n\n{_now()} Created {name} with an empty design.\n".encode()
            )
            check_stop(self.study)
            if self.exists():
                raise ValueError("study/ already exists.")
            staging.rename(self.study)

    def state(self):
        local(self.study)
        if not self.exists():
            raise ValueError("No study yet. Run python -m lab init STUDY_ID.")
        state = read_json(self.state_file)
        if (not isinstance(state, dict) or set(state) != {"format", "study_id", "revisions", "runs"}
                or type(state["format"]) is not int or state["format"] != 1
                or not valid_id(state["study_id"]) or not isinstance(state["revisions"], dict)
                or not isinstance(state["runs"], list)):
            raise ValueError("Invalid STATE.json")
        for revision, checksum in state["revisions"].items():
            if not re.fullmatch("[1-9][0-9]*", revision):
                raise ValueError("Invalid revision in STATE.json")
            _require_digest(checksum)
        return state

    def draft(self, state):
        data, docs, missing = _read_design(self.study / "design")
        identity = docs["identity"]
        if identity["study_id"] != state["study_id"]:
            raise ValueError("identity.json.study_id must match STATE.json")
        return data, identity["revision"], missing

    def _registry(self, state):
        previous = []
        expected = []
        for row in state["runs"]:
            if (not isinstance(row, dict) or set(row) != {"id", "sha256"}
                    or not valid_id(row["id"])):
                raise ValueError("Invalid run index in STATE.json")
            _require_digest(row["sha256"])
            path = local(self.index / (row["id"] + ".json"))
            data = path.read_bytes()
            if digest(data) != row["sha256"]:
                raise ValueError(f"Run metadata changed: {path.name}")
            record = decode(data, path.name)
            validate_record(record, previous, state["revisions"])
            if record["run_id"] != row["id"]:
                raise ValueError("Run ID mismatch")
            previous.append(record)
            expected.append(path.name)
        exact(self.index, expected)
        return previous

    def verify(self, revision):
        """Verify one registered revision independently of the editable draft."""
        state = self.state()
        key = str(revision)
        if key not in state["revisions"]:
            raise ValueError("Unknown frozen revision. Use status to see available revisions.")
        folder = self.snapshots / key
        exact(folder, ("manifest.json", "design"))
        raw = local(folder / "manifest.json").read_bytes()
        if digest(raw) != state["revisions"][key]:
            raise ValueError("Manifest digest differs from STATE.json")
        manifest = decode(raw, "manifest.json")
        data, docs, missing = _read_design(folder / "design")
        if (not isinstance(manifest, dict) or manifest.get("files") != _hashes(data)
                or manifest.get("study_id") != state["study_id"]
                or manifest.get("revision") != int(key)
                or docs["identity"]["revision"] != int(key)
                or docs["identity"]["study_id"] != state["study_id"] or missing):
            raise ValueError(f"Snapshot {key} failed design verification")
        return manifest

    def inspect(self):
        """Report structural integrity separately from readiness for a new freeze."""
        if not self.exists():
            _, missing = blank()
            return "UNCONFIGURED", None, missing
        state = self.state()
        self._registry(state)
        exact(self.snapshots, state["revisions"])
        data, revision, missing = self.draft(state)
        current = None
        for key in state["revisions"]:
            manifest = self.verify(key)
            if key == str(revision):
                current = manifest
        if current and current["files"] == _hashes(data):
            return "FROZEN", state, []
        if revision is not None and revision <= max(map(int, state["revisions"]), default=0):
            missing.append("identity.json.revision must increase after a change")
        return ("DRAFT" if missing else "READY"), state, missing

    def freeze(self):
        with writer(self.study):
            state = self.state()
            exact(self.snapshots, state["revisions"])
            self._registry(state)
            for key in state["revisions"]:
                self.verify(key)
            data, revision, missing = self.draft(state)
            if missing:
                raise ValueError("Incomplete design\n" + "\n".join(missing))
            if revision <= max(map(int, state["revisions"]), default=0):
                raise ValueError("Use a new, higher revision. Frozen files cannot be overwritten.")
            manifest = {
                "study_id": state["study_id"], "revision": revision,
                "template_version": __version__, "frozen_utc": _now(), "files": _hashes(data),
            }
            raw = encode(manifest)
            with TemporaryDirectory(dir=self.study) as tmp:
                folder = Path(tmp)
                (folder / "design").mkdir()
                for name, content in data.items():
                    (folder / "design" / name).write_bytes(content)
                (folder / "manifest.json").write_bytes(raw)
                check_stop(self.study)
                folder.rename(self.snapshots / str(revision))
            state["revisions"][str(revision)] = digest(raw)
            replace_json(self.state_file, state)
            return revision, digest(raw)

    def record(self, metadata):
        with writer(self.study):
            state = self.state()
            previous = self._registry(state)
            validate_record(metadata, previous, state["revisions"])
            self.verify(metadata["revision"])
            raw = encode(metadata)
            name = metadata["run_id"]
            check_stop(self.study)
            with (self.index / (name + ".json")).open("xb") as output:
                output.write(raw)
            state["runs"].append({"id": name, "sha256": digest(raw)})
            replace_json(self.state_file, state)
            return name
