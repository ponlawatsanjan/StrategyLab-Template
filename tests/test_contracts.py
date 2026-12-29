"""Check neutral defaults, partial drafts and cross-file freeze rules."""

from copy import deepcopy
import json
import unittest

from lab.contracts import NAMES, valid_id, validate
from tests.samples import DESIGN, contract, portfolio


def blank():
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in DESIGN.glob("*.json")}


class ContractTests(unittest.TestCase):
    def test_every_choice_is_blank(self):
        docs = blank()
        self.assertEqual(set(docs), set(NAMES))
        self.assertEqual(len(docs), 8)
        for name, doc in docs.items():
            self.assertEqual(doc["schema_version"], 1)
            self.assertEqual(doc["extensions"], {})
            for key, value in doc.items():
                if key == "schema_version" or key == "extensions":
                    continue
                if name == "identity" and key == "authority":
                    self.assertEqual(value, "NONE")
                else:
                    self.assertIn(value, (None, []), f"{name}.{key}")
        errors, missing = validate(docs)
        self.assertEqual(errors, [])
        self.assertIn("identity.json.study_id", " ".join(missing))
        self.assertIn("asset.json.instruments", " ".join(missing))

    def test_portable_identifiers_are_distinct_from_symbols(self):
        for name in ("a", "my_study-1", "x" * 56):
            self.assertTrue(valid_id(name))
        for name in (None, [], "../a", "7.TEST/Q", "id\n", "x" * 57, "prn", "CoM1", "LPT9"):
            self.assertFalse(valid_id(name))

    def test_invalid_documents_are_reported_without_mutating_input(self):
        for value in (False, None, "text", 1.5, [], {}):
            with self.subTest(value=value):
                self.assertTrue(validate(value)[0])
                docs = portfolio()
                docs["asset"]["instruments"] = [value]
                before = deepcopy(docs)
                self.assertTrue(validate(docs)[0])
                self.assertEqual(docs, before)

    def test_bad_core_fields_and_arbitrary_extension_values(self):
        for name, key, value in (
            ("identity", "authority", "ENABLED"),
            ("identity", "study_id", "aux"),
            ("identity", "revision", True),
            ("identity", "revision", 0),
            ("clock", "availability", "  "),
            ("clock", "schema_version", 2),
            ("clock", "custom", True),
            ("strategy", "output", {}),
            ("experiment", "metrics", [None]),
            ("ledger", "extensions", {"amount": float("inf")}),
            ("strategy", "parameters", {"amount": float("nan")}),
        ):
            with self.subTest(name=name, key=key, value=value):
                docs = portfolio()
                docs[name][key] = value
                self.assertTrue(validate(docs)[0])
        docs = portfolio()
        docs["clock"]["extensions"]["custom"] = True
        self.assertEqual(validate(docs), ([], []))

    def test_unanswered_fields_block_freeze(self):
        docs = portfolio()
        docs["strategy"]["parameters"] = None
        docs["acceptance"]["tests"] = []
        docs["venue"]["costs"] = None
        docs["asset"]["instruments"][1]["symbol"] = docs["asset"]["instruments"][0]["symbol"]
        errors, missing = validate(docs)
        self.assertEqual(errors, [])
        for key in ("strategy.json.parameters", "acceptance.json.tests", "venue.json.costs",
                    "asset.json.instruments[1].symbol"):
            self.assertIn(key, " ".join(missing))

    def test_inapplicability_requires_reasons_and_signal_scope(self):
        docs = portfolio()
        docs["strategy"].update(output="signals", parameters={})
        for name in ("venue", "ledger"):
            docs[name] = blank()[name]
        self.assertEqual(len(validate(docs)[1]), 2)
        for name in ("venue", "ledger"):
            docs[name]["inapplicable_reason"] = "Only testing forecasts"
        self.assertEqual(validate(docs), ([], []))
        docs["ledger"]["fees"] = "Fee assumption"
        self.assertTrue(validate(docs)[1])
        docs["ledger"]["fees"] = None
        docs["strategy"]["output"] = "targets"
        self.assertTrue(validate(docs)[1])

    def test_multiplier_and_calendar_date(self):
        for key, value in (("multiplier", "0.00"), ("multiplier", "-7"), ("multiplier", 5),
                           ("expiry", "2099-02-29"), ("expiry", "20990228")):
            with self.subTest(key=key, value=value):
                docs = contract()
                docs["asset"]["instruments"][0][key] = value
                self.assertTrue(validate(docs)[0])
        docs = contract()
        docs["asset"]["instruments"][0]["multiplier"] = "0.001"
        self.assertEqual(validate(docs), ([], []))
