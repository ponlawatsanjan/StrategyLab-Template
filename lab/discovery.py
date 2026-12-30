"""Finite, development-only candidate search. No strategy or score defaults."""

from datetime import datetime, timedelta, timezone
from math import isfinite

from .files import digest, encode


ROLES = {
    "propose": "researcher", "expect": "checker", "implement": "implementer",
    "check": "checker", "evaluate": "implementer", "review": "checker",
}
CONVERSATIONS = {"researcher": "Review", "implementer": "Developer 1", "checker": "Developer 2"}
# Only these stage outputs are included in the next worker's request.
VISIBLE = {
    "propose": (),
    "expect": ("propose",),
    "implement": ("propose",),
    "check": ("propose", "expect", "implement"),
    "evaluate": ("propose", "implement"),
    "review": ("propose", "expect", "implement", "check", "evaluate"),
}
RESULTS = {
    "propose": ("hypothesis", "mechanism", "falsifier", "parameters"),
    "expect": ("expected", "checks"),
    "implement": ("evidence",),
    "check": ("verdict", "reason"),
    "evaluate": ("score", "evidence"),
    "review": ("verdict", "reason"),
}
PLAN_TEXT = ("objective", "universe", "development_data", "benchmark", "constraints", "metric")
LIMITS = ("max_candidates", "max_retries", "task_timeout_seconds")
PLAN_KEYS = (*PLAN_TEXT, *LIMITS, "direction", "threshold", "deadline_utc")


def utc_now():
    return datetime.now(timezone.utc)


def instant(text):
    if not isinstance(text, str) or "T" not in text or not text.endswith("Z"):
        raise ValueError("Use an ISO UTC timestamp ending in Z.")
    return datetime.fromisoformat(text)


def stamp(when):
    return when.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _keys(obj, keys, name):
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise ValueError(f"{name} requires exactly: {', '.join(keys)}")


def _text(value, key):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} needs nonblank text.")


def _number(value, key):
    if type(value) not in (int, float) or (type(value) is float and not isfinite(value)):
        raise ValueError(f"{key} needs a finite JSON number.")


def new_search(plan, study_id, now):
    _keys(plan, PLAN_KEYS, "Search plan")
    for key in PLAN_TEXT:
        _text(plan[key], key)
    for key in LIMITS:
        minimum = 0 if key == "max_retries" else 1
        if type(plan[key]) is not int or plan[key] < minimum:
            raise ValueError(f"{key} must be an integer of at least {minimum}.")
    _number(plan["threshold"], "threshold")
    if plan["direction"] not in ("maximize", "minimize"):
        raise ValueError("direction must be maximize or minimize.")
    if instant(plan["deadline_utc"]) <= now:
        raise ValueError("The search deadline must be in the future.")
    return {
        "format": 1, "study_id": study_id, "created_utc": stamp(now),
        "plan": plan, "plan_sha256": digest(encode(plan)), "history": [],
        "candidate": 1, "attempt": 1, "stage": "propose", "status": "READY",
        "active": None, "current": {}, "feedback": None, "rejected": [],
        "reason": None, "finalist": None,
    }


def summary(book, now, stopped=False):
    status = book["status"]
    active = book["active"]
    if status in ("READY", "CLAIMED"):
        if stopped:
            status = "STOPPED"
        elif now >= instant(book["plan"]["deadline_utc"]):
            status = "EXPIRED"
    stage = book["stage"]
    role = ROLES.get(stage)
    return {
        "status": status, "stage": stage, "role": role, "conversation": CONVERSATIONS.get(role),
        "candidate": book["candidate"], "attempt": book["attempt"],
        "task_id": active["task_id"] if active else None,
        "due_utc": active["due_utc"] if active else None,
        "overdue": bool(active and now >= instant(active["due_utc"])),
        "tasks_closed": len(book["history"]), "rejected": len(book["rejected"]),
        "max_candidates": book["plan"]["max_candidates"],
        "retries_left": book["plan"]["max_retries"] + 1 - book["attempt"],
        "deadline_utc": book["plan"]["deadline_utc"],
        "reason": book["reason"], "finalist": book["finalist"],
        "plan_sha256": book["plan_sha256"],
    }


def request(book):
    """Return the current role's packet, excluding private checker expectations."""
    active = book["active"]
    if not active:
        raise ValueError("No task is claimed.")
    stage = active["stage"]
    inputs = {name: book["current"][name] for name in VISIBLE[stage]}
    # Reference the most recent successful submission for each visible input.
    sources = {}
    for row in reversed(book["history"]):
        if row["candidate"] != active["candidate"]:
            break
        name = row["stage"]
        if name in inputs and name not in sources and row["result"] is not None:
            sources[name] = {"task_id": row["task_id"], "sha256": digest(encode(row["result"]))}
    if stage == "propose":
        inputs["rejected"] = book["rejected"]
    if book["feedback"] and stage in ("implement", "expect", "propose"):
        inputs["feedback"] = book["feedback"]
    return {**active, "study_id": book["study_id"], "plan": book["plan"], "sources": sources,
            "conversation": CONVERSATIONS[active["role"]],
            "output_dir": "study/work/discovery/" + active["task_id"],
            "plan_sha256": book["plan_sha256"], "inputs": inputs}


def claim(book, now, task_id, worker_digest):
    if summary(book, now)["status"] != "READY":
        raise ValueError("No task available. Check loop status before dispatch.")
    plan = book["plan"]
    seconds = min(plan["task_timeout_seconds"],
                  (instant(plan["deadline_utc"]) - now).total_seconds())
    stage = book["stage"]
    proposal = book["current"].get("propose")
    book["active"] = {
        "task_id": task_id, "candidate": book["candidate"], "attempt": book["attempt"],
        "stage": stage, "role": ROLES[stage], "started_utc": stamp(now),
        "due_utc": stamp(now + timedelta(seconds=seconds)),
        "proposal_sha256": digest(encode(proposal)) if proposal else None,
        "worker_sha256": worker_digest,
    }
    book["status"] = "CLAIMED"
    return request(book)


def _proposal_key(result):
    mechanism = " ".join(result["mechanism"].casefold().split())
    return digest(encode([mechanism, result["parameters"]]))


def _validate_result(stage, result, rejected):
    _keys(result, RESULTS[stage], stage)
    for key, value in result.items():
        if key == "parameters":
            if not isinstance(value, dict):
                raise ValueError("parameters must be a JSON object.")
        elif key == "score":
            _number(value, key)
        else:
            _text(value, key)
    if stage in ("check", "review") and result["verdict"] not in ("PASS", "RETRY", "BLOCK"):
        raise ValueError("Choose PASS, RETRY or BLOCK.")
    if stage == "propose":
        fingerprint = _proposal_key(result)
        if any(row["key"] == fingerprint for row in rejected):
            raise ValueError("Duplicate mechanism and parameters. Submit a distinct candidate.")


def _finish(book, status, reason):
    book.update(status=status, reason=reason, stage=None)


def _retry(book, stage, reason):
    if book["attempt"] > book["plan"]["max_retries"]:
        _finish(book, "BLOCKED", "Retry budget exhausted. " + reason)
        return
    book["attempt"] += 1
    book["feedback"] = reason
    if stage not in ("propose", "expect"):
        book["current"] = {k: v for k, v in book["current"].items() if k in ("propose", "expect")}
        book["stage"] = "implement"


def _decide(book):
    current, plan = book["current"], book["plan"]
    score = current["evaluate"]["score"]
    threshold = plan["threshold"]
    meets = score >= threshold if plan["direction"] == "maximize" else score <= threshold
    if meets:
        book["finalist"] = {
            "candidate": book["candidate"], "score": score,
            "proposal_sha256": digest(encode(current["propose"])),
        }
        _finish(book, "FINALIST", "Development threshold met. Independent validation is separate.")
        return
    proposal = current["propose"]
    book["rejected"].append({
        "candidate": book["candidate"], "key": _proposal_key(proposal),
        "hypothesis": proposal["hypothesis"], "mechanism": proposal["mechanism"],
        "parameters": proposal["parameters"], "score": score, "reason": current["review"]["reason"],
    })
    if book["candidate"] >= plan["max_candidates"]:
        _finish(book, "EXHAUSTED", "Candidate budget exhausted. No selection.")
    else:
        book.update(candidate=book["candidate"] + 1, attempt=1, stage="propose",
                    current={}, feedback=None)


def complete(book, task_id, result, now, *, recovery=None):
    """Commit exactly one result or a recorded manual recovery to an in-memory queue."""
    active = book["active"]
    if not active or active["task_id"] != task_id:
        raise ValueError("No matching active task. Check loop status.")
    stage = active["stage"]
    if now >= instant(book["plan"]["deadline_utc"]):
        raise ValueError("Search expired. Keep partial results for review.")
    if recovery is not None:
        _text(recovery, "recovery reason")
    else:
        if now >= instant(active["due_utc"]):
            raise ValueError("Overdue task. Confirm the worker is idle before recovery.")
        _validate_result(stage, result, book["rejected"])
    book["history"].append({**active, "finished_utc": stamp(now),
                            "result": result, "recovery": recovery})
    book.update(active=None, status="READY")
    if recovery is not None:
        _retry(book, stage, recovery)
        return
    book["current"][stage] = result
    if result.get("verdict") == "BLOCK":
        _finish(book, "BLOCKED", result["reason"])
    elif result.get("verdict") == "RETRY":
        _retry(book, stage, result["reason"])
    elif stage == "review":
        _decide(book)
    else:
        stages = list(ROLES)
        book["stage"] = stages[stages.index(stage) + 1]
