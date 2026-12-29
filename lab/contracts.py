"""Validate the bundled draft schema and the additional rules for freezing a study."""

from datetime import date
import json
from pathlib import Path
import re


_SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schemas" / "design.schema.json"
_SCHEMA = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
NAMES = tuple(_SCHEMA["required"])
_ID = _SCHEMA["properties"]["identity"]["properties"]["study_id"]["pattern"]
_TYPES = {str: "string", list: "array", dict: "object", int: "integer", type(None): "null"}


def valid_id(name: object) -> bool:
    """Check a portable internal ID. Venue symbols are data and can contain punctuation."""
    return (
        isinstance(name, str)
        and re.fullmatch(_ID, name) is not None
        and not re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", name.upper())
    )


def _shape(value, rule, path, errors):
    """Interpret only the keywords in the local schema. No external references."""
    if "$ref" in rule:
        rule = _SCHEMA["$defs"][rule["$ref"].split("/")[-1]]
    if "type" in rule:
        allowed = rule["type"]
        if isinstance(allowed, str):
            allowed = [allowed]
        if _TYPES.get(type(value)) not in allowed:
            errors.append(f"{path} must be {' or '.join(allowed)}")
            return
    if "const" in rule and value != rule["const"]:
        errors.append(f"{path} must be {rule['const']!r}")
    if "enum" in rule and value not in rule["enum"]:
        errors.append(f"{path} must be one of {rule['enum']}")
    if value is None:
        return
    if "properties" in rule:
        fields = rule["properties"]
        for key in rule["required"]:
            if key not in value:
                errors.append(f"{path} is missing {key}")
        for key, item in value.items():
            if key in fields:
                child = f"{key}.json" if rule is _SCHEMA else f"{path}.{key}"
                _shape(item, fields[key], child, errors)
            elif rule.get("additionalProperties") is False:
                errors.append(f"{path} has unknown field {key!r}")
    if "items" in rule:
        for index, item in enumerate(value):
            _shape(item, rule["items"], f"{path}[{index}]", errors)
    if "minimum" in rule and value < rule["minimum"]:
        errors.append(f"{path} must be at least {rule['minimum']}")
    if "pattern" in rule and not re.search(rule["pattern"], value):
        errors.append(f"{path} has an invalid format")
    if rule.get("format") == "date":
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            parsed = None
        if not parsed or parsed.isoformat() != value:
            errors.append(f"{path} must be a calendar date in YYYY-MM-DD form")


def _readiness(documents):
    """Check completeness of a well-formed draft, without judging its economics."""
    signals = documents["strategy"]["output"] == "signals"
    for name in NAMES:
        fields = documents[name]
        for key in _SCHEMA["properties"][name]["required"]:
            if key in ("schema_version", "extensions", "predecessor", "exceptions"):
                continue
            item = fields[key]
            path = f"{name}.json.{key}"
            if name in ("venue", "ledger"):
                reason = key == "inapplicable_reason"
                if signals != reason:
                    if item is not None:
                        yield f"{path} must be null for the selected output"
                    continue
            if item is None or item == []:
                yield f"{path} needs a value"

    symbols = set()
    for index, instrument in enumerate(documents["asset"]["instruments"]):
        path = f"asset.json.instruments[{index}]"
        symbol = instrument["symbol"]
        if symbol is not None and symbol in symbols:
            yield f"{path}.symbol duplicates an earlier instrument"
        symbols.add(symbol)
        terms = list(_SCHEMA["$defs"]["instrument"]["required"])
        if (instrument["product"] or "").strip().lower() == "expiring_contract":
            terms.extend(["multiplier", "expiry", "settlement"])
        for key in terms:
            if instrument.get(key) is None:
                yield f"{path}.{key} needs a value"


def validate(documents: dict) -> tuple[list[str], list[str]]:
    """Return structural errors, then freeze blockers for a structurally valid draft."""
    try:
        # Also check arbitrary nested user parameters and extension records.
        json.dumps(documents, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, RecursionError):
        return ["Design must contain finite, UTF-8 JSON values"], []
    errors = []
    _shape(documents, _SCHEMA, "design", errors)
    if not errors:
        study_id = documents["identity"]["study_id"]
        if study_id is not None and not valid_id(study_id):
            errors.append("identity.json.study_id must be a portable identifier")
    return (errors, []) if errors else ([], list(_readiness(documents)))
