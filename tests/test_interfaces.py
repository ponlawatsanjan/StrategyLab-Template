"""Offline demonstrations of the boundaries. No economic model is assumed."""

import json
import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone

from lab.contracts import validate
from lab.interfaces import Decision, Event, Observation, as_of
from tests.samples import contract, portfolio


NOW = datetime(2030, 1, 1, tzinfo=UTC)
STEP = timedelta(minutes=1)


class CutoffTests(unittest.TestCase):
    def test_change_actual_future_values(self):
        visible = Observation(NOW - STEP, NOW, {"value": 1})
        delayed = Observation(NOW - STEP, NOW + STEP, {"value": 2})
        future = Observation(NOW + STEP, NOW + STEP, {"value": 3})
        original = (visible, delayed, future)
        altered = (
            visible,
            replace(delayed, payload={"value": 20}),
            replace(future, payload={"value": 30}),
        )

        def echo(rows):
            return Decision("echo", "signals", tuple(row.payload for row in rows), {})

        before = echo(as_of(original, NOW))
        self.assertEqual(before.items, ({"value": 1},))
        self.assertEqual(before, echo(as_of(altered, NOW)))
        # Negative control. Feeding the full sequence must expose the mutation.
        self.assertNotEqual(echo(original), echo(altered))
        self.assertNotEqual(echo(as_of(original, NOW + STEP)), echo(as_of(altered, NOW + STEP)))

    def test_inclusive_cutoff_and_stable_tie_order_across_offsets(self):
        local_time = NOW.astimezone(timezone(timedelta(hours=3)))
        first = Observation(local_time, local_time, {"id": 2})
        second = Observation(NOW, NOW, {"id": 1})
        self.assertEqual(as_of([first, second], NOW), (first, second))

    def test_naive_timestamps_are_rejected(self):
        naive = NOW.replace(tzinfo=None)
        with self.assertRaises(ValueError):
            as_of([], naive)
        for row in (Observation(naive, NOW, {}), Observation(NOW + STEP, naive, {})):
            with self.assertRaises(ValueError):
                as_of([row], NOW)


class CounterLedger:
    """A bounded test counter whose complete checkpoint fits in one JSON object."""

    def apply(self, *, account, event):
        seen = account["seen"]
        record = {
            "decision": event.decision_id,
            "at": event.occurred_at.isoformat(),
            "kind": event.kind,
            "data": dict(event.payload),
        }
        if event.event_id in seen:
            if seen[event.event_id] != record:
                raise ValueError("conflicting event")
            return account
        value = account["value"] + event.payload["delta"]
        if abs(value) > account["limit"]:
            raise ValueError("exposure limit exceeded")
        return {**account, "value": value, "seen": {**seen, event.event_id: record}}


class RecoveryTests(unittest.TestCase):
    def test_worked_example_in_methods(self):
        account = {"value": 10, "limit": 10, "seen": {}}
        fee = Event("fee", "one", NOW, "fee", {"delta": -1})
        first = self.ledger.apply(account=account, event=fee)
        final = self.ledger.apply(account=first, event=fee)
        self.assertEqual(final["value"], 9)
        self.assertLess(final["value"], 10)

    def setUp(self):
        self.ledger = CounterLedger()
        self.start = {"value": 0, "limit": 2, "seen": {}}
        self.a = Event("a", "one", NOW, "change", {"delta": 2})
        self.b = Event("b", "two", NOW + STEP, "change", {"delta": -1})

    def test_restart_and_redelivery(self):
        after_a = self.ledger.apply(account=self.start, event=self.a)
        uninterrupted = self.ledger.apply(account=after_a, event=self.b)
        restored = json.loads(json.dumps(after_a))
        repeated = self.ledger.apply(account=restored, event=self.a)
        resumed = self.ledger.apply(account=repeated, event=self.b)
        self.assertEqual(resumed, uninterrupted)
        self.assertEqual(resumed["value"], 1)
        self.assertEqual(list(resumed["seen"]), ["a", "b"])
        self.assertEqual(self.start, {"value": 0, "limit": 2, "seen": {}})

    def test_conflict_and_limit_survive_restart(self):
        after_a = self.ledger.apply(account=self.start, event=self.a)
        restored = json.loads(json.dumps(after_a))
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.ledger.apply(account=restored, event=replace(self.a, payload={"delta": 1}))
        with self.assertRaisesRegex(ValueError, "limit"):
            self.ledger.apply(account=restored, event=replace(self.b, payload={"delta": 1}))
        self.assertEqual(restored, after_a)


class StudyTests(unittest.TestCase):
    def test_distinct_designs_can_freeze(self):
        for build in (portfolio, contract):
            with self.subTest(study=build.__name__):
                self.assertEqual(validate(build()), ([], []))

    def test_missing_contract_terms_block_freeze(self):
        for field in ("multiplier", "expiry", "settlement"):
            with self.subTest(field=field):
                docs = contract()
                del docs["asset"]["instruments"][0][field]
                errors, blockers = validate(docs)
                self.assertIn(field, " ".join(errors + blockers))
