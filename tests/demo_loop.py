"""Try two manufactured candidates in a temporary folder, with no real study."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from lab.discovery import stamp
from lab.loop import Loop
from lab.workspace import Workspace


def main():
    with TemporaryDirectory(prefix="discovery-rehearsal-") as root:
        workspace = Workspace(root)
        workspace.initialize("rehearsal")
        queue = Loop(workspace)
        queue.start({
            "objective": "Test the controller on two generated numbers",
            "universe": "Fictional labels", "development_data": "Generated integers",
            "benchmark": "Expected echo", "constraints": "No external data",
            "metric": "Echoed number", "direction": "maximize", "threshold": 2,
            "max_candidates": 2, "max_retries": 0, "task_timeout_seconds": 60,
            "deadline_utc": stamp(datetime.now(timezone.utc) + timedelta(minutes=10)),
        })
        print("Synthetic rehearsal only. The scores are candidate numbers.")
        worker = Path(__file__).with_name("demo_worker.py")
        while queue.status()["status"] == "READY":
            pending = queue.status()
            result = queue.run(worker, steps=1)
            print(f"Candidate {pending['candidate']} | {pending['stage']:<10} | "
                  f"{pending['conversation']:<11} | {result['status']}")
            if result["candidate"] != pending["candidate"]:
                print("  Below threshold. Keep the result and request a different proposal.")
        final = queue.status()
        if final["status"] != "FINALIST" or final["tasks_closed"] != 12:
            raise SystemExit("Unexpected rehearsal outcome.")
        print("12 tasks, 1 rejection, 1 simulated finalist. No study was retained.")


if __name__ == "__main__":
    main()
