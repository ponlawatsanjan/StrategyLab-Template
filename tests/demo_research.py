"""Try every research command with generated numbers in a disposable study."""

from datetime import timedelta
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from lab.discovery import stamp, utc_now
from lab.reporting import export
from lab.search import search
from lab.workspace import Workspace


def example():
    rng = Random(27)
    benchmark = [rng.uniform(-.014, .019) for _ in range(72)]
    panel = {}
    for name, deviation, scale in [
        ("A · Wide swings", .005, .06), ("B · Below reference", -.006, .006),
        ("C · Narrow range", .004, .009), ("D · Mixed outcome", -.001, .019),
    ]:
        panel[name] = [r + deviation + rng.uniform(-scale, scale) for r in benchmark]
    # Demonstration rules only. Nothing here is copied into new studies.
    config = {
        "objective": "Synthetic rehearsal · Compare four generated return paths against a shared reference.",
        "periods_per_year": 12, "risk_free": 0, "target": 0, "benchmark": benchmark,
        "metric": "excess_return", "direction": "maximize", "candidates": panel,
        "checks": [{"metric": "excess_return", "op": ">=", "limit": .03},
                   {"metric": "max_drawdown", "op": "<=", "limit": .10},
                   {"metric": "stressed_return", "op": ">=", "limit": 0}],
        "robustness": {"train": 23, "test": 8, "gap": 1, "block": 4, "simulations": 500,
                       "seed": 42, "partitions": 6, "cost_stress": .001},
    }
    budget = {"max_candidates": 4, "batch_size": 2, "timeout_seconds": 60,
              "deadline_utc": stamp(utc_now() + timedelta(minutes=5))}
    return config, budget


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        workspace = Workspace(root)
        workspace.initialize("synthetic_rehearsal")
        report, _ = search(workspace, *example())
        if report["status"] != "FINALIST" or report["batch"] != 2:
            raise SystemExit("Unexpected synthetic outcome.")
    destination = Path(__file__).resolve().parents[1] / "outputs"
    bundle = export(destination, "demo", report)
    print("Synthetic rehearsal only. No private study was accessed.")
    for row in report["candidates"]:
        print(row["id"][0], row["status"], row["reason"])
    print("Dashboard:", destination / "demo.html")
    print("Report bundle:", bundle)
