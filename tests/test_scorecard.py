"""Teach the two-rule example in docs/ROBUSTNESS.md using a disposable queue."""

from datetime import timedelta
from fractions import Fraction
import json
from tempfile import TemporaryDirectory
import unittest

from lab.discovery import stamp, utc_now
from lab.loop import Loop
from lab.workspace import Workspace


# Fabricated equity marks. These settings belong only to this exercise.
REFERENCE = (100, 102, 106, 110)
PATHS = ((100, 120, 90, 130), (100, 105, 102, 115))


def measure(marks):
    if len(marks) != len(REFERENCE) or any(v <= 0 for v in marks):
        raise ValueError("A complete positive equity path is required for this example.")
    high = marks[0]
    worst = Fraction(0)
    for mark in marks:
        high = max(high, mark)
        worst = max(worst, Fraction(high - mark, high))
    advantage = Fraction(marks[-1], marks[0]) - Fraction(REFERENCE[-1], REFERENCE[0])
    qualifies = advantage >= Fraction(3, 100) and worst <= Fraction(10, 100)
    return {"score": int(qualifies), "evidence": f"Advantage {advantage}, drawdown {worst}"}


def rehearse():
    """Use hand-worked answers as controls. This is a single-program rehearsal."""
    outcomes = []
    with TemporaryDirectory(prefix="scorecard-") as root:
        study = Workspace(root)
        study.initialize("practice")
        queue = Loop(study)
        queue.start({
            "objective": "Exercise a two-rule score",
            "universe": "Generated equity paths",
            "development_data": "Four synthetic observations per path, no cash flows",
            "benchmark": "Matched path from 100 to 110",
            "constraints": "At least 3 points of excess return and at most 10% drawdown",
            "metric": "1 if both requirements hold, otherwise 0 for a complete path",
            "direction": "maximize", "threshold": 1, "max_candidates": 2,
            "max_retries": 0, "task_timeout_seconds": 60,
            "deadline_utc": stamp(utc_now() + timedelta(minutes=10)),
        })
        while queue.status()["status"] == "READY":
            task = queue.claim()
            number = task["candidate"]
            marks = PATHS[number - 1]
            stage = task["stage"]
            if stage == "propose":
                result = {"mechanism": "Assess a manufactured path",
                          "parameters": {"path": number},
                          "hypothesis": "This path meets both requirements.",
                          "falsifier": "Either limit is missed."}
            elif stage == "expect":
                result = {"expected": "A fall from 100 to 80 fails the drawdown rule.",
                          "checks": "Check the loss even if the final mark is high."}
            elif stage == "implement":
                control = measure((100, 80, 115, 120))
                result = {"evidence": json.dumps(control)}
            elif stage == "check":
                control = json.loads(task["inputs"]["implement"]["evidence"])
                valid = control["score"] == 0
                result = {"verdict": "PASS" if valid else "BLOCK",
                          "reason": "Check the known 20% drawdown."}
            elif stage == "evaluate":
                result = measure(marks)
            else:
                expected = (0, 1)[number - 1]
                valid = task["inputs"]["evaluate"]["score"] == expected
                result = {"verdict": "PASS" if valid else "BLOCK",
                          "reason": "Compare with the hand calculation in the guide."}
            status = queue.submit(task["task_id"], result)
            if stage == "review":
                observed = task["inputs"]["evaluate"]
                outcomes.append((number, observed["score"], status["status"]))
    return outcomes


class ScorecardExampleTests(unittest.TestCase):
    def test_checked_adverse_result_advances_to_a_distinct_candidate(self):
        self.assertEqual(rehearse(), [(1, 0, "READY"), (2, 1, "FINALIST")])

    def test_hand_calculation_and_inclusive_boundaries(self):
        self.assertEqual(measure(PATHS[0])["evidence"], "Advantage 1/5, drawdown 1/4")
        self.assertEqual(measure(PATHS[1])["evidence"], "Advantage 1/20, drawdown 1/35")
        self.assertEqual(measure((100, 90, 110, 113))["score"], 1)
        self.assertEqual(measure((100, 90, 110, 112))["score"], 0)
        self.assertEqual(measure((100, 89, 110, 113))["score"], 0)

    def test_incomplete_path_has_no_score(self):
        with self.assertRaises(ValueError):
            measure((100, 130))


if __name__ == "__main__":
    print("Synthetic scorecard only. No market data or live chats.")
    for number, score, status in rehearse():
        print(f"Candidate {number} | score {score} | review PASS | {status}")
