"""Two fictional study specifications. Nothing here is loaded by the CLI."""

import json
from pathlib import Path


DESIGN = Path(__file__).resolve().parents[1] / "templates" / "design"


def _study(name: str) -> dict:
    docs = {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in DESIGN.glob("*.json")
    }
    docs["identity"].update(study_id=name, revision=1)
    docs["venue"].update(
        market="Fictional test market",
        constraints="Whole units only",
        costs="One test credit per accepted change",
        source="Manufactured test rules",
    )
    docs["clock"].update(
        calendar="Three fictional sessions",
        timezone="UTC",
        observation="Session close",
        availability="One minute after close",
        decision_cutoff="Two minutes after close",
        effective_time="Next session open",
        tie_break="Increasing sequence number",
        gaps="Skip the decision",
    )
    docs["ledger"].update(
        opening_resources="100 test credits and zero positions",
        precision="Integer credits",
        valuation="Last available mark",
        fees="Charge once per accepted change",
        exposure="No borrowing",
        reservations="Reserve committed credits until completion",
        settlement="Transfer on completion",
        restart="Restore balances, reservations and event IDs",
    )
    docs["experiment"].update(
        datasets=["Fictional session marks"],
        prior_exposure="All manufactured inputs known in advance",
        windows="All three sessions for development",
        benchmarks=["Independent hand calculation"],
        sensitivity="Delay publication by one session",
        selection="Compare one fixed case against expected events",
    )
    docs["acceptance"].update(
        tests=["Check decision times", "Compare event order and balances"],
        tolerances="Exact agreement",
        failure_criteria="Any unexplained difference",
        independent_checks="Reconstruct the expected sequence by hand",
        scope="Synthetic checks only",
    )
    return docs


def portfolio() -> dict:
    """A multi-instrument specification with no base and quote pair."""
    docs = _study("portfolio_study")
    docs["asset"]["instruments"] = [
        dict(symbol=symbol, product="share", unit="share", currency="credit", precision="whole")
        for symbol in ("TEST.A", "TEST.B")
    ]
    docs["strategy"].update(
        hypothesis="Both target weights are available at the decision cutoff.",
        falsifier="A target depends on a mark published after the cutoff.",
        inputs=["Session marks", "Target weights"],
        state="Last eligible marks",
        parameters={"weights": ["0.4", "0.6"]},
        output="targets",
    )
    docs["experiment"].update(
        question="Are target weights independent of future data?",
        candidates=["Two-share fixture"],
        metrics=["Number of decisions affected by future changes"],
    )
    return docs


def contract() -> dict:
    """A symbol that cannot serve as a safe internal file identifier."""
    docs = _study("contract_study")
    docs["asset"]["instruments"] = [
        dict(
            symbol="7.TEST/Q",
            product="expiring_contract",
            unit="contract",
            currency="credit",
            precision="whole",
            multiplier="5",
            expiry="2099-06-30",
            settlement="Cash at the final mark",
        )
    ]
    docs["clock"]["calendar"] = "Three consecutive sessions ending on the expiry date"
    docs["strategy"].update(
        hypothesis="Accepted changes keep exposure within the declared limit until expiry.",
        falsifier="The position exceeds the limit or remains open after settlement.",
        inputs=["Current exposure", "Time to expiry"],
        state="Open obligations",
        parameters={"position_limit": 1},
        output="proposals",
    )
    docs["ledger"].update(
        exposure="At most one contract",
        settlement="Apply the contract multiplier at cash settlement",
    )
    docs["experiment"].update(
        question="Are the exposure limit and final settlement respected?",
        candidates=["Single-contract fixture"],
        metrics=["Peak position", "Final settlement error"],
    )
    return docs
