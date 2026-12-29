"""Synthetic loop rehearsal. Scores are candidate numbers, never market results.

This single program plays every role. It cannot demonstrate independent review.
Use in a disposable study only. It reads one task on stdin and emits one result.
"""

import json
from pathlib import Path
import sys


def respond(task):
    stage = task["stage"]
    number = task["candidate"]
    inputs = task["inputs"]
    label = f"synthetic value {number}"
    if stage == "propose":
        return {
            "hypothesis": f"The fixture can preserve the number {number}.",
            "mechanism": "Echo the supplied number.",
            "parameters": {"value": number},
            "falsifier": "The observed number differs from its input.",
        }
    if stage == "expect":
        return {"expected": label, "checks": "Compare the echoed label exactly."}
    if stage == "implement":
        value = inputs["propose"]["parameters"]["value"]
        return {"evidence": f"synthetic value {value}"}
    if stage == "check":
        matches = inputs["expect"]["expected"] == inputs["implement"]["evidence"]
    elif stage == "evaluate":
        return {"score": number, "evidence": "Synthetic score equals the candidate number."}
    elif stage == "review":
        matches = inputs["evaluate"]["score"] == number
    else:
        raise ValueError(f"Unknown stage {stage}")
    if matches:
        return {"verdict": "PASS", "reason": "Synthetic values agree."}
    return {"verdict": "BLOCK", "reason": "Synthetic values disagree."}


if __name__ == "__main__":
    task = json.load(sys.stdin)
    receipt = {key: task[key] for key in ("task_id", "candidate", "attempt", "stage")}
    receipt["input_names"] = sorted(task["inputs"])
    with Path("demo_step.json").open("x", encoding="utf-8") as file:
        json.dump(receipt, file)
    print(json.dumps(respond(task)))
