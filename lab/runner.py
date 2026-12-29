"""Run an explicitly selected, trusted local Python worker for one task."""

from collections.abc import Callable
from os import fstat
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryFile
from time import monotonic

from .files import decode, encode


MAX_BYTES = 1024 * 1024
_POLL_SECONDS = 0.05


class WorkerError(ValueError):
    """A worker failed without returning a usable result."""


def run_worker(script: Path, task: dict, *, folder: Path, timeout: float,
               stopped: Callable[[], bool]) -> dict:
    """Exchange one JSON object in each direction, without invoking a shell.

    The caller supplies an existing private working directory and a script
    chosen by the operator. Workers run with the user's privileges. They must
    finish all work in the direct process and keep large artifacts in folder.
    """
    if type(timeout) not in (int, float) or not 0 < timeout <= sys.float_info.max:
        raise WorkerError("Worker timeout must be positive and finite.")
    if not isinstance(task, dict):
        raise WorkerError("Expected a JSON task object.")
    try:
        payload = encode(task)
    except (ValueError, TypeError, RecursionError):
        raise WorkerError("Invalid JSON task.") from None
    if len(payload) > MAX_BYTES:
        raise WorkerError("Worker input exceeds 1 MiB.")

    deadline = monotonic() + timeout

    def check():
        if stopped():
            raise WorkerError("STOP requested. Worker task cancelled.")
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise WorkerError("Worker timed out.")
        return min(remaining, _POLL_SECONDS)

    try:
        if not isinstance(script, (str, Path)):
            raise WorkerError("Select a local .py worker file.")
        script = Path(script).resolve()
        if script.suffix.lower() != ".py" or not script.is_file():
            raise WorkerError("Select an existing local .py worker file.")
        if not isinstance(folder, (str, Path)) or not Path(folder).is_dir():
            raise WorkerError("Worker output directory must exist.")
        check()
        # File-backed streams avoid pipe deadlocks when a worker exits without
        # reading its input or generates more output than a pipe can buffer.
        with TemporaryFile() as request, TemporaryFile() as response:
            request.write(payload)
            request.seek(0)
            with subprocess.Popen(
                [sys.executable, "-B", "-X", "utf8", str(script)], cwd=folder,
                stdin=request, stdout=response, stderr=subprocess.DEVNULL,
            ) as process:
                try:
                    while True:
                        interval = check()
                        if fstat(response.fileno()).st_size > MAX_BYTES:
                            raise WorkerError("Worker output exceeds 1 MiB.")
                        try:
                            status = process.wait(timeout=interval)
                            break
                        except subprocess.TimeoutExpired:
                            continue
                finally:
                    if process.poll() is None:
                        process.kill()
            check()
            if status:
                raise WorkerError(f"Worker exited with code {status}.")
            response.seek(0)
            raw = response.read(MAX_BYTES + 1)
    except OSError:
        raise WorkerError("Cannot run worker. Check the script and output directory.") from None

    if len(raw) > MAX_BYTES:
        raise WorkerError("Worker output exceeds 1 MiB.")
    try:
        result = decode(raw, "worker output")
    except ValueError:
        # A JSON decoder error can quote private data, including repeated keys.
        raise WorkerError("Worker must emit one valid UTF-8 JSON object.") from None
    if not isinstance(result, dict):
        raise WorkerError("Worker must emit one JSON object.")
    return result
