"""One opt-in discovery queue. Every state mutation uses the study writer lock."""

from contextlib import contextmanager
import os
from pathlib import Path
import sys
import uuid

from . import discovery as flow
from .files import check_stop, digest, encode, local, read_json, replace_json, writer
from .runner import run_worker


class Loop:
    def __init__(self, workspace):
        self.workspace = workspace
        self.study = workspace.study
        self.directory = self.study / "discovery"
        self.state = self.directory / "queue.json"
        self.work = self.study / "work" / "discovery"
        self.runner = self.directory / ".runner"
        self.owns_runner = False

    def stopped(self):
        return any(os.path.lexists(folder / "STOP") for folder in (self.study, self.study.parent))

    def _load(self):
        identity = self.workspace.state()["study_id"]
        if not os.path.lexists(self.state):
            raise ValueError("No discovery plan. See docs/LOOP.md.")
        wrapper = read_json(self.state)
        if not isinstance(wrapper, dict) or set(wrapper) != {"queue", "sha256"}:
            raise ValueError("Invalid queue envelope.")
        book = wrapper["queue"]
        if (not isinstance(book, dict) or wrapper["sha256"] != digest(encode(book))
                or book.get("format") != 1 or book.get("study_id") != identity
                or book.get("plan_sha256") != digest(encode(book.get("plan")))):
            raise ValueError("Queue integrity check failed. Inspect the last trusted backup.")
        return book

    def _save(self, book):
        check_stop(self.study)
        replace_json(self.state, {"queue": book, "sha256": digest(encode(book))})

    def _single_owner(self):
        if not self.owns_runner and os.path.lexists(self.runner):
            raise ValueError("A program controls this queue. Inspect status before recovery.")

    def start(self, plan):
        with writer(self.study):
            identity = self.workspace.state()["study_id"]
            if os.path.lexists(self.directory) or os.path.lexists(self.work):
                raise ValueError("Discovery already exists. Resume it or use a fresh study.")
            book = flow.new_search(plan, identity, flow.utc_now())
            local(self.directory).mkdir()
            self._save(book)
            return flow.summary(book, flow.utc_now())

    def status(self):
        if not os.path.lexists(self.directory):
            return {"status": "NOT_STARTED", "stage": None, "role": None,
                    "conversation": None, "candidate": None, "task_id": None}
        return flow.summary(self._load(), flow.utc_now(), self.stopped())

    def packet(self):
        return flow.request(self._load())

    def history(self):
        book = self._load()
        return {"plan": book["plan"], "plan_sha256": book["plan_sha256"],
                "history": book["history"]}

    def claim(self, worker_digest=None):
        with writer(self.study):
            self._single_owner()
            book = self._load()
            task_id = f"T{len(book['history']) + 1:06d}-{uuid.uuid4().hex[:12]}"
            task = flow.claim(book, flow.utc_now(), task_id, worker_digest)
            folder = local(self.work / task_id)
            folder.mkdir(parents=True)
            (folder / "task.json").write_bytes(encode(task))
            self._save(book)
            return task

    def submit(self, task_id, result=None, recovery=None):
        with writer(self.study):
            self._single_owner()
            book = self._load()
            flow.complete(book, task_id, result, flow.utc_now(), recovery=recovery)
            self._save(book)
            return flow.summary(book, flow.utc_now(), self.stopped())

    @contextmanager
    def _program(self):
        """Prevent an overlapping invocation even between consecutive claims."""
        with writer(self.study):
            self._load()
            self._single_owner()
            with local(self.runner).open("x") as lock:
                lock.write(str(os.getpid()))
            self.owns_runner = True
        try:
            yield
        finally:
            self.owns_runner = False
            self.runner.unlink()

    def run(self, script, steps=None):
        if steps is not None and (type(steps) is not int or steps < 1):
            raise ValueError("--steps must be positive.")
        script = Path(script).resolve()
        if script.suffix.lower() != ".py" or not script.is_file():
            raise ValueError("Choose a trusted local .py program with --worker.")
        expected = digest(script.read_bytes())
        with self._program():
            count = 0
            state = self.status()
            if state["status"] == "CLAIMED":
                raise ValueError("A task is already claimed. Inspect loop status and loop task.")
            while state["status"] == "READY" and (steps is None or count < steps):
                if digest(script.read_bytes()) != expected:
                    raise ValueError("Worker changed during the search. Review it before resuming.")
                task = self.claim(expected)
                task_id = task["task_id"]
                remaining = (flow.instant(task["due_utc"]) - flow.utc_now()).total_seconds()
                try:
                    result = run_worker(script, task, folder=local(self.work / task_id),
                                        timeout=remaining, stopped=self.stopped)
                    state = self.submit(task_id, result)
                except (ValueError, OSError) as exc:
                    raise ValueError(
                        f"Task {task_id} interrupted. Inspect loop status before recovery. {exc}"
                    ) from exc
                count += 1
            return state


def add_commands(commands):
    parser = commands.add_parser("loop", help="Coordinate a bounded development search")
    actions = parser.add_subparsers(dest="action", required=True)
    start = actions.add_parser("start", help="Lock a new development plan in the current study")
    start.add_argument("plan", type=Path)
    actions.add_parser("status", help="Inspect progress without claiming work")
    actions.add_parser("history", help="Read the plan and closed task results")
    actions.add_parser("report", help="Save a private dashboard and discovery report")
    actions.add_parser("claim", help="Reserve one task and print its worker packet")
    actions.add_parser("task", help="Display the pending packet without issuing another task")
    submit = actions.add_parser("submit", help="Record a result for the pending task")
    submit.add_argument("task_id")
    submit.add_argument("result", type=Path)
    recover = actions.add_parser("recover", help="Abandon a confirmed inactive task and use a retry")
    recover.add_argument("task_id")
    recover.add_argument("--reason", required=True)
    run = actions.add_parser("run", help="Use a trusted local Python worker until a limit is reached")
    run.add_argument("--worker", type=Path, required=True)
    run.add_argument("--steps", type=int, help="Maximum tasks for this invocation")


def dispatch(workspace, args):
    queue = Loop(workspace)
    if args.action == "report":
        from .reporting import publish, queue_report
        saved = publish(workspace, "loop", queue_report(queue))
        print(encode({"reports": saved.relative_to(workspace.study.parent).as_posix()}).decode("ascii"))
        return
    actions = {
        "start": lambda: queue.start(read_json(args.plan)),
        "status": queue.status,
        "history": queue.history,
        "claim": queue.claim,
        "task": queue.packet,
        "submit": lambda: queue.submit(args.task_id, read_json(args.result)),
        "recover": lambda: queue.submit(args.task_id, recovery=args.reason),
        "run": lambda: queue.run(args.worker, args.steps),
    }
    result = actions[args.action]()
    print(encode(result).decode("ascii"), end="")
    if args.action in ("submit", "recover", "run") and not queue.stopped():
        # A filesystem error in a derived view must never suggest retrying a committed task.
        try:
            from .reporting import publish, queue_report
            publish(workspace, "loop", queue_report(queue))
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Queue saved. Run lab loop report to refresh the dashboard. {exc}", file=sys.stderr)
