"""Strict JSON and local filesystem helpers shared by the offline commands."""

from contextlib import contextmanager
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def digest(data):
    return sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key {key!r}")
        obj[key] = value
    return obj


def _finite(text):
    number = float(text)
    if not math.isfinite(number):
        raise ValueError("non-finite number")
    return number


def decode(data, source):
    try:
        return json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique,
                          parse_float=_finite, parse_constant=_finite)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"{source}: {exc}") from exc


def local(path):
    """Call before reading or writing through a fixed workspace path."""
    if path.resolve() != path.absolute() or path.is_symlink():
        raise ValueError(f"Linked paths are not supported: {path}")
    return path


def exact(folder, expected):
    actual = {item.name for item in local(folder).iterdir()}
    if actual != set(expected):
        diff = ", ".join(sorted(actual ^ set(expected)))
        raise ValueError(f"{folder}: missing or unexpected files: {diff}")


def read_json(path):
    return decode(local(path).read_bytes(), path)


def replace_json(path, obj):
    """Replace one state file atomically in the same directory."""
    local(path)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        staged = Path(handle.name)
        try:
            handle.write(encode(obj))
        except BaseException:
            handle.close()
            staged.unlink(missing_ok=True)
            raise
    try:
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


@contextmanager
def writer(study):
    """Only one local state update at a time. Leave a stale lock on a hard stop."""
    local(study)
    check_stop(study)
    if not study.is_dir():
        raise ValueError("No study yet. Run python -m lab init STUDY_ID.")
    lock = study / ".writer"
    try:
        handle = lock.open("x")
    except FileExistsError as exc:
        raise ValueError("Writer lock present. See the recovery steps in START_HERE.md.") from exc
    with handle:
        handle.write(str(os.getpid()))
    try:
        check_stop(study)
        yield
    finally:
        lock.unlink()


def check_stop(study):
    for folder in (study.parent, study):
        if os.path.lexists(folder / "STOP"):
            raise ValueError("STOP present. Inspect the study before resuming.")
