"""Design and verify one offline research study."""

import argparse
from pathlib import Path

from . import __version__
from . import loop
from .files import check_stop, read_json
from .workspace import Workspace


def report(workspace, full=False, ready=False):
    phase, state, missing = workspace.inspect()
    print(phase, " | Offline research | No trading authority")
    try:
        check_stop(workspace.study)
    except ValueError:
        print("STOP present. Changes are blocked.")
    if state is None:
        print("Next: python -m lab init STUDY_ID")
    else:
        keys = sorted(state["revisions"], key=int)
        print("Study:", state["study_id"])
        print("Frozen revisions:", ", ".join(keys) or "none")
        print("Run records:", len(state["runs"]))
        queue = loop.Loop(workspace).status()
        if queue["status"] != "NOT_STARTED":
            print("Discovery:", queue["status"], "| Details: python -m lab loop status")
        if phase == "FROZEN":
            print("Design matches a verified snapshot. Review evidence separately.")
        elif phase == "READY":
            print("Next: review the design, then run python -m lab freeze")
        else:
            print("Next: edit study/design/ and run python -m lab check")
    if full:
        print("Structure valid.")
        if missing:
            print("Open requirements:")
            for item in missing:
                print(" -", item)
    if ready and missing:
        raise ValueError("Study is incomplete.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    loop.add_commands(commands)
    commands.add_parser("status", help="Show study progress")
    new = commands.add_parser("init", help="Create a blank, local study")
    new.add_argument("study_id")
    check = commands.add_parser("check", help="Check files and list missing decisions")
    check.add_argument("--ready", action="store_true", help="Fail if the design is incomplete")
    commands.add_parser("freeze", help="Snapshot a complete design")
    verify = commands.add_parser("verify", help="Verify one frozen design and manifest")
    verify.add_argument("revision", type=int)
    record = commands.add_parser("record", help="Append checked run metadata")
    record.add_argument("metadata", type=Path)
    args = parser.parse_args()
    workspace = Workspace()
    if args.command == "loop":
        loop.dispatch(workspace, args)
    elif args.command == "init":
        workspace.initialize(args.study_id)
        report(workspace)
    elif args.command == "check":
        report(workspace, full=True, ready=args.ready)
    elif args.command == "status":
        report(workspace)
    elif args.command == "freeze":
        revision, checksum = workspace.freeze()
        print(f"Frozen revision {revision}. Manifest SHA-256: {checksum}")
    elif args.command == "verify":
        manifest = workspace.verify(args.revision)
        print(f"Verified revision {args.revision}, {len(manifest['files'])} design files.")
    elif args.command == "record":
        name = workspace.record(read_json(args.metadata))
        print("Recorded:", name)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, OverflowError) as exc:
        raise SystemExit(f"Blocked: {exc}")
