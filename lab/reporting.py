"""Generate offline research summaries without contacting any external service."""

from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from . import discovery
from .assessment import rank
from .files import check_stop, digest, encode, local, writer


def queue_report(queue):
    """Read one verified queue snapshot. Keep superseded attempts as evidence."""
    book = queue._load()
    now = discovery.utc_now()
    state = discovery.summary(book, now, queue.stopped())
    plan = book["plan"]
    rows = {}
    for event in book["history"]:
        number = event["candidate"]
        row = rows.setdefault(number, {
            "id": str(number), "name": f"Candidate {number}", "status": "PENDING",
            "reason": "Awaiting a reviewed result.", "evidence": "", "score": None,
            "checks": [], "metrics": {}, "returns": [],
        })
        result = event["result"]
        stage = event["stage"]
        note = event["recovery"] or result.get("reason") or result.get("evidence") or "Recorded"
        row["evidence"] += f"{event['task_id']} · {stage} · attempt {event['attempt']} · {note}\n"
        if event["recovery"] or result.get("verdict") == "RETRY":
            row.update(status="RETRY", reason=note, score=None)
        elif result.get("verdict") == "BLOCK":
            row.update(status="BLOCKED", reason=note, score=None)
        elif stage == "propose":
            row["name"] = result["hypothesis"]
        elif stage == "evaluate":
            row.update(score=result["score"], status="PENDING", reason="Waiting for calculation review.")
        elif stage == "review":
            success = bool(state["finalist"] and state["finalist"]["candidate"] == number)
            op = ">=" if plan["direction"] == "maximize" else "<="
            line = f"Score {row['score']}, required {op} {plan['threshold']}. {note}"
            row.update(status="FINALIST" if success else "FAIL", reason=line,
                       checks=[{"metric": plan["metric"], "op": op, "limit": plan["threshold"],
                                "value": row["score"], "status": "PASS" if success else "FAIL"}])
    if state["status"] == "BLOCKED" and book["candidate"] in rows:
        rows[book["candidate"]].update(status="BLOCKED", reason=state["reason"])
    return {
        "study_id": book["study_id"], "generated_utc": discovery.stamp(now),
        "status": state["status"], "objective": plan["objective"],
        "reason": state["reason"] or f"Stage {state['stage']} · {state['conversation']}. "
                  f"{state['tasks_closed']} tasks closed. Deadline {plan['deadline_utc']}.",
        "completed": state["rejected"] + int(state["finalist"] is not None),
        "budget": plan["max_candidates"], "metric": plan["metric"],
        "direction": plan["direction"], "candidates": rank(rows.values(), plan["direction"]),
        "benchmark": [], "robustness": None, "source_sha256": digest(encode(book)),
        "progress": state,
    }


def summary_text(report):
    lines = [
        f"{report['study_id']} · {report['status']} · {report['generated_utc']}",
        report["objective"], report["reason"],
        f"Candidates completed {report['completed']} / {report['budget']}",
        f"Ranking by {report['metric']} ({report['direction']})",
        f"Source SHA-256 {report['source_sha256']}",
        "Development evidence only. Reserve separate data for validation.",
    ]
    details = report["robustness"]
    if details:
        wf, pbo = details["walk_forward"], details["pbo"]
        lines += ["", "Panel diagnostics",
                  f"Walk-forward excess return {wf['excess_return']} over {len(wf['windows'])} windows",
                  f"Walk-forward maximum drawdown {wf['max_drawdown']}",
                  f"Overfitting probability {pbo['probability']} across {pbo['splits']} splits",
                  f"Return range across variants {details['sensitivity']['return_range']}"]
    for pos, row in enumerate(report["candidates"], 1):
        lines += ["", f"{pos}. {row['id']} · {row['status']} · score {row['score']}",
                  row["name"], row["reason"]]
        for check in row["checks"]:
            lines.append(f"  {check['status']}  {check['metric']} {check['op']} {check['limit']}"
                         f"  observed {check['value']}")
        for key, value in row["metrics"].items():
            lines.append(f"  {key} = {value if value is not None else 'unavailable'}")
        lines.append(row["evidence"])
    return "\n".join(lines) + "\n"


def export(parent, kind, report, *, study=None):
    """Publish an immutable report bundle and replace only its dashboard shortcut."""
    from .dashboard import render
    html = render(report).encode("utf-8")
    local(parent).mkdir(parents=True, exist_ok=True)
    folder = local(parent / f"{kind}-{uuid4().hex}")
    with TemporaryDirectory(dir=parent) as tmp:
        temp = Path(tmp)
        bundle = temp / "bundle"
        bundle.mkdir()
        (bundle / "dashboard.html").write_bytes(html)
        (bundle / "report.json").write_bytes(encode(report))
        (bundle / "report.txt").write_bytes(summary_text(report).encode("utf-8"))
        latest = temp / "latest.html"
        latest.write_bytes(html)
        if study is not None:
            check_stop(study)
        bundle.rename(folder)
        latest.replace(local(parent / (kind + ".html")))
    return folder


def publish(workspace, kind, report):
    with writer(workspace.study):
        return export(workspace.study / "reports", kind, report, study=workspace.study)
