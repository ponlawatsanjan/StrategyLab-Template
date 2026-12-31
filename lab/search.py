"""Run a bounded search over a fixed panel or batches from a trusted local provider."""

import os
from pathlib import Path
from uuid import uuid4

from . import assessment, robustness
from .discovery import _keys, instant, stamp, utc_now
from .files import check_stop, digest, encode, local, read_json, replace_json, writer
from .reporting import export
from .runner import run_worker


def _validate(config, budget, provider):
    assessment.validate(config)
    _keys(budget, ("batch_size", "max_candidates", "deadline_utc", "timeout_seconds"), "Budget")
    for key in ("batch_size", "max_candidates", "timeout_seconds"):
        if type(budget[key]) is not int or budget[key] < 1:
            raise ValueError(f"{key} must be a positive integer.")
    limit = budget["max_candidates"]
    if budget["batch_size"] > limit:
        raise ValueError("batch_size exceeds max_candidates.")
    settings = config["robustness"]
    if settings is not None:
        if budget["batch_size"] < 2:
            raise ValueError("Panel diagnostics require at least two candidates in the first batch.")
        robustness.validate_settings(settings, len(config["benchmark"]), limit)
    values = config["candidates"]
    if provider is not None:
        if values:
            raise ValueError("Leave candidates empty when using a provider.")
        if provider.suffix.lower() != ".py" or not provider.is_file():
            raise ValueError("Choose a trusted local .py provider.")
    elif len(values) != limit:
        raise ValueError("Supply exactly max_candidates return arrays or select a provider.")
    else:
        assessment.validate_panel(config)
    return instant(budget["deadline_utc"])


def _read_state(path):
    wrapper = read_json(path)
    _keys(wrapper, ("data", "sha256"), "Search state")
    state = wrapper["data"]
    if not isinstance(state, dict) or digest(encode(state)) != wrapper["sha256"]:
        raise ValueError("Search checkpoint integrity check failed.")
    return state


def _save(study, path, state):
    check_stop(study)
    replace_json(path, {"data": state, "sha256": digest(encode(state))})


def _obtain(provider, work, state, config, budget, deadline, stopped):
    previous = state["panel"]
    count = min(budget["batch_size"], budget["max_candidates"] - len(previous))
    if provider is None:
        # Predeclare the order by sorted ID. Do not select batches from observed scores.
        keys = sorted(config["candidates"])[len(previous):len(previous)+count]
        return {key: config["candidates"][key] for key in keys}
    if digest(provider.read_bytes()) != state["provider_sha256"]:
        raise ValueError("Provider changed. Stop and review the study.")
    task = {
        "study_id": state["study_id"], "objective": config["objective"], "count": count,
        "previous": state["previous"], "observations": len(config["benchmark"]),
        "deadline_utc": budget["deadline_utc"],
    }
    work.mkdir()
    (work / "task.json").write_bytes(encode(task))
    timeout = min(budget["timeout_seconds"], (deadline - utc_now()).total_seconds())
    outputs = run_worker(provider, task, folder=work, timeout=timeout, stopped=stopped)
    _keys(outputs, ("candidates",), "Provider response")
    batch = outputs["candidates"]
    if not isinstance(batch, dict) or len(batch) != count or previous.keys() & batch.keys():
        raise ValueError("Return exactly the requested count with fresh candidate IDs.")
    return batch


def _decide(report, budget, deadline):
    report["budget"] = budget["max_candidates"]
    passed = next((row for row in report["candidates"] if row["status"] == "PASS"), None)
    if utc_now() >= deadline:
        status, reason = "EXPIRED", "Deadline reached. Late results cannot qualify."
    elif any(row["status"] == "BLOCKED" for row in report["candidates"]):
        status, reason = "BLOCKED", "A required metric is unavailable. Inspect the evidence."
    elif passed:
        status = "FINALIST"
        passed["status"] = status
        reason = f"{passed['id']} ranked first among passing candidates. Validate separately."
    elif report["completed"] >= report["budget"]:
        status, reason = "EXHAUSTED", "The budget was spent without a passing candidate."
    else:
        status, reason = "READY", "No candidate qualified. Continue with the next batch."
    report.update(status=status, reason=reason)


def _empty(state, config, budget):
    return {
        "study_id": state["study_id"], "generated_utc": stamp(utc_now()),
        "objective": config["objective"], "metric": config["metric"],
        "direction": config["direction"], "completed": 0, "budget": budget["max_candidates"],
        "candidates": [], "benchmark": [], "robustness": None,
        "source_sha256": state["plan_sha256"],
    }


def search(workspace, config, budget, provider=None, steps=None):
    """Advance until a verdict, deadline, STOP, interruption or invocation limit."""
    if steps is not None and (type(steps) is not int or steps < 1):
        raise ValueError("--steps must be positive.")
    provider = Path(provider).resolve() if provider is not None else None
    deadline = _validate(config, budget, provider)
    study = workspace.study
    folder = local(study / "search")
    path = local(folder / "checkpoint.json")
    plan = {"analysis": config, "budget": budget}
    signature = digest(encode(plan))
    fingerprint = digest(provider.read_bytes()) if provider else None

    def stopped():
        return any(os.path.lexists(p / "STOP") for p in (study, study.parent))

    with writer(study):
        study_id = workspace.state()["study_id"]
        if os.path.lexists(path):
            state = _read_state(path)
            if (state["study_id"] != study_id or state["plan_sha256"] != signature
                    or digest(encode(read_json(folder / "plan.json"))) != signature
                    or state["provider_sha256"] != fingerprint):
                raise ValueError("Search plan, study or provider changed. Use the original inputs.")
            if state["status"] != "READY":
                raise ValueError(f"Search is {state['status']}. Inspect study/search/ before any new work.")
        else:
            if deadline <= utc_now():
                raise ValueError("Set a future UTC deadline.")
            folder.mkdir()
            replace_json(folder / "plan.json", plan)
            state = {"study_id": study_id, "plan_sha256": signature, "provider_sha256": fingerprint,
                     "panel": {}, "previous": [], "status": "READY", "history": []}
            _save(study, path, state)
        count = 0
        while state["status"] == "READY" and (steps is None or count < steps):
            check_stop(study)
            work = local(folder / ("batch-" + uuid4().hex))
            try:
                if utc_now() >= deadline:
                    raise ValueError("Search deadline elapsed before the next batch.")
                if provider:
                    # A crash or STOP cannot cause a silent repeat of an external calculation.
                    state.update(status="INTERRUPTED", pending=work.name)
                    _save(study, path, state)
                batch = _obtain(provider, work, state, config, budget, deadline, stopped)
                check_stop(study)
                panel = {**state["panel"], **batch}
                report = assessment.assess({**config, "candidates": panel}, study_id)
                _decide(report, budget, deadline)
                state["panel"] = panel
                state["previous"] = [{k: row[k] for k in ("id", "score", "reason")}
                                     for row in report["candidates"]]
            except (ValueError, OSError, OverflowError) as exc:
                check_stop(study)
                if state["panel"]:
                    report = assessment.assess({**config, "candidates": state["panel"]}, study_id)
                else:
                    report = _empty(state, config, budget)
                status = "EXPIRED" if utc_now() >= deadline else "BLOCKED"
                report.update(status=status, reason=str(exc), budget=budget["max_candidates"])
            report.update(plan_sha256=signature, provider_sha256=fingerprint,
                          batch=len(state["history"]) + 1, limits=budget)
            saved = export(study / "reports", "search", report, study=study)
            state["history"].append({
                "report": saved.relative_to(study).as_posix(), "sha256": digest(encode(report)),
                "status": report["status"], "provider_folder": state.pop("pending", None),
            })
            state["status"] = report["status"]
            _save(study, path, state)
            count += 1
        return report, saved
