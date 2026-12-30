"""Exercise the discovery state machine with a fixed clock and fabricated inputs."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import unittest

from lab.discovery import PLAN_KEYS, claim, complete, new_search, request, stamp, summary
from tests.demo_worker import respond


NOW = datetime(2030, 1, 1, tzinfo=UTC)
DEADLINE = NOW + timedelta(minutes=10)
PLAN = {
    "objective": "Compare generated labels",
    "universe": "Artificial observations",
    "development_data": "Fixture only",
    "benchmark": "Manual calculation",
    "constraints": "Use the development fixture",
    "metric": "Difference from expectation",
    "direction": "minimize",
    "threshold": 1,
    "max_candidates": 2,
    "max_retries": 1,
    "task_timeout_seconds": 30,
    "deadline_utc": stamp(DEADLINE),
}


def start(**changes):
    return new_search({**PLAN, **changes}, "test_study", NOW)


def take(book, now=NOW):
    return claim(book, now, f"task_{len(book['history']) + 1}", None)


def advance(book, **changes):
    task = take(book)
    complete(book, task["task_id"], {**respond(task), **changes}, NOW)
    return task


class DiscoveryTests(unittest.TestCase):
    def test_plan_is_empty_until_supplied(self):
        path = Path(__file__).resolve().parents[1] / "templates/discovery/plan.json"
        empty = json.loads(path.read_bytes())
        self.assertEqual(set(empty), set(PLAN_KEYS))
        self.assertTrue(all(value is None for value in empty.values()))
        with self.assertRaises(ValueError):
            new_search(empty, "test_study", NOW)
        for key in PLAN:
            with self.subTest(missing=key), self.assertRaises(ValueError):
                new_search({k: v for k, v in PLAN.items() if k != key}, "test_study", NOW)

    def test_invalid_plans(self):
        for changes in (
            {"extra": "ignored?"}, {"universe": " "}, {"metric": 1},
            {"direction": "higher"}, {"threshold": True}, {"threshold": "1"},
            {"threshold": float("nan")}, {"threshold": float("inf")},
            {"max_candidates": 0}, {"max_retries": -1}, {"max_retries": False},
            {"task_timeout_seconds": 0}, {"task_timeout_seconds": 1.5},
            {"deadline_utc": stamp(NOW)}, {"deadline_utc": DEADLINE.isoformat()},
            {"deadline_utc": "tomorrow"}, {"deadline_utc": None},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                start(**changes)
        self.assertEqual(start(threshold=10**500)["status"], "READY")

    def test_bad_results_leave_claim_intact(self):
        book = start()
        for stage, bad in (
            ("propose", [{"hypothesis": None}, {"parameters": []},
                         {"parameters": {"nested": [float("inf")]}}]),
            ("expect", [{"expected": " "}, {"checks": 42}]),
            ("implement", [{"evidence": []}]),
            ("check", [{"verdict": "OK"}, {"reason": None}]),
            ("evaluate", [{"score": value} for value in
                          ("2", True, None, float("nan"), float("-inf"))]),
            ("review", [{"verdict": False}, {"reason": ""}]),
        ):
            task = take(book)
            self.assertEqual(task["stage"], stage)
            valid = respond(task)
            before = deepcopy(book)
            for result in (None, {}, {**valid, "extra": 0}, *({**valid, **row} for row in bad)):
                with self.subTest(stage=stage, result=result), self.assertRaises(ValueError):
                    complete(book, task["task_id"], result, NOW)
                self.assertEqual(book, before)
            complete(book, task["task_id"], valid, NOW)

    def test_distinct_inputs_and_inclusive_minimum_threshold(self):
        book = start()
        with self.assertRaises(ValueError):
            request(book)
        for stage, role, inputs in (
            ("propose", "researcher", {"rejected"}),
            ("expect", "checker", {"propose"}),
            ("implement", "implementer", {"propose"}),
            ("check", "checker", {"propose", "expect", "implement"}),
            ("evaluate", "implementer", {"propose", "implement"}),
            ("review", "checker", {"propose", "expect", "implement", "check", "evaluate"}),
        ):
            task = advance(book)
            self.assertEqual((task["stage"], task["role"]), (stage, role))
            self.assertEqual(set(task["inputs"]), inputs)
        self.assertEqual(book["status"], "FINALIST")
        self.assertEqual(book["finalist"]["score"], PLAN["threshold"])
        self.assertEqual(book["finalist"]["proposal_sha256"], task["proposal_sha256"])
        self.assertEqual(len(book["history"]), 6)
        with self.assertRaises(ValueError):
            take(book)

    def test_conversation_routing_through_selection(self):
        book = start()
        for stage, conversation in (
            ("propose", "Review"), ("expect", "Developer 2"),
            ("implement", "Developer 1"), ("check", "Developer 2"),
            ("evaluate", "Developer 1"), ("review", "Developer 2"),
        ):
            with self.subTest(stage=stage):
                for packet in (summary(book, NOW), advance(book)):
                    self.assertEqual((packet["stage"], packet["conversation"]), (stage, conversation))
        final = summary(book, NOW)
        self.assertEqual(final["status"], "FINALIST")
        self.assertIsNone(final["conversation"])

    def test_deadline_clamps_claim_and_blocks_late_recovery(self):
        book = start()
        task = take(book, DEADLINE - timedelta(seconds=2))
        self.assertEqual(task["due_utc"], stamp(DEADLINE))
        self.assertEqual(summary(book, NOW, stopped=True)["status"], "STOPPED")
        self.assertEqual(summary(book, DEADLINE)["status"], "EXPIRED")
        for reason in (None, "Worker confirmed idle"):
            with self.assertRaises(ValueError):
                complete(book, task["task_id"], respond(task), DEADLINE, recovery=reason)
        self.assertFalse(book["history"])
        with self.assertRaises(ValueError):
            take(start(), DEADLINE)

    def test_timeout_requires_reconciliation_and_spends_retry(self):
        book = start()
        advance(book)
        task = take(book)
        due = NOW + timedelta(seconds=PLAN["task_timeout_seconds"])
        self.assertTrue(summary(book, due)["overdue"])
        with self.assertRaises(ValueError):
            complete(book, task["task_id"], respond(task), due)
        with self.assertRaises(ValueError):
            take(book, due)
        with self.assertRaises(ValueError):
            complete(book, task["task_id"], None, due, recovery=" ")
        complete(book, task["task_id"], None, due, recovery="Worker is idle")
        retry = take(book, due)
        self.assertEqual((retry["stage"], retry["attempt"]), ("expect", 2))
        self.assertEqual(retry["inputs"]["feedback"], "Worker is idle")
        complete(book, retry["task_id"], None, due, recovery="Still unresolved")
        self.assertEqual(book["status"], "BLOCKED")
        self.assertEqual(book["history"][1]["recovery"], "Worker is idle")
        self.assertIsNone(book["finalist"])

    def test_review_retry_discards_score_but_preserves_record(self):
        book = start()
        for _ in range(5):
            advance(book)
        advance(book, verdict="RETRY", reason="Recheck calculation")
        self.assertEqual(set(book["current"]), {"propose", "expect"})
        self.assertEqual(book["history"][4]["result"]["score"], 1)
        retry = advance(book)
        self.assertEqual((retry["stage"], retry["attempt"]), ("implement", 2))
        self.assertEqual(set(retry["inputs"]), {"propose", "feedback"})
        advance(book, verdict="RETRY", reason="Calculation still incorrect")
        self.assertEqual(book["status"], "BLOCKED")
        self.assertIsNone(book["finalist"])

    def test_rejection_feedback_and_duplicate_detection(self):
        book = start(threshold=0, max_retries=0)
        advance(book, mechanism="Echo the input", parameters={"value": 1, "enabled": True})
        for _ in range(5):
            advance(book)
        task = take(book)
        self.assertEqual((task["candidate"], task["attempt"]), (2, 1))
        feedback, = task["inputs"]["rejected"]
        self.assertEqual((feedback["mechanism"], feedback["score"]), ("Echo the input", 1))
        same = dict(respond(task), mechanism=" ECHO  the INPUT ",
                    parameters={"enabled": True, "value": 1})
        with self.assertRaises(ValueError):
            complete(book, task["task_id"], same, NOW)
        changed = {**same, "parameters": {"value": 2, "enabled": True}}
        complete(book, task["task_id"], changed, NOW)
        for _ in range(5):
            advance(book)
        self.assertEqual(book["status"], "EXHAUSTED")
        self.assertIsNone(book["finalist"])
        self.assertEqual(len(book["rejected"]), 2)

    def test_failed_review_overrides_good_score(self):
        book = start()
        for _ in range(5):
            advance(book)
        advance(book, verdict="BLOCK", reason="No reproducible result")
        self.assertEqual(book["status"], "BLOCKED")
        self.assertIsNone(book["finalist"])
        self.assertEqual(book["reason"], "No reproducible result")
