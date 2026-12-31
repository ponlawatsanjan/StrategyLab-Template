# Your first study

One copy holds one study with as many revisions and trials as you need. Use another copy for an unrelated project. All commands run from the repository root. Use Python 3.11 or newer. On Windows, you can replace `python` with `py`.

## 1. Check your copy

```sh
python -m lab status
python -B -m unittest discover -v
```

A clean copy reports **UNCONFIGURED**. Tests use temporary directories and need no account, network, market data or third-party packages.

Try `python -B -m tests.demo_research` and open `outputs/demo.html`. The [dashboard guide](docs/ANALYSIS.md) explains how the two-batch rehearsal works and how to connect your own return series or generator after initialization.

Before a real search, choose [which robustness tests to run](docs/ROBUSTNESS.md). Try `python -B -m tests.test_scorecard` to see why a higher-return candidate can fail. For Review, Dot and two developer chats, follow the [five-minute relay setup](docs/REVIEW_DOT.md) for the prompts, delivery log and stopping rules.

## 2. Give it a name

```sh
python -m lab init my_study
```

Choose an internal ID of 1–56 characters. Start with an ASCII letter, then use letters, digits, underscores or hyphens. Avoid reserved device names. This ID is separate from the symbols you study. Initialization refuses to overwrite `study/`.

**Still looking for a strategy?** Follow the [discovery loop](docs/LOOP.md) and [five-minute relay](docs/REVIEW_DOT.md). You can search before filling in the eight design files. Try `python -B -m tests.demo_loop` to see two simulated candidates in a disposable workspace. If the search produces a finalist, return here to define and freeze it for a separate evaluation.

**Already have a strategy?** Open **`study/design/experiment.json`**. Start with the question you want to answer. Then describe the hypothesis and what would disprove it in `study/design/strategy.json`. Keep the originals in `templates/` blank.

## 3. Fill in your design

Set `revision` to `1` in the local `identity.json`. Choose one or more instruments. Define data availability, the strategy output and, where applicable, how transactions affect the account. Use the [field guide](docs/DESIGN.md) for formats and the rules for a signal-only study.

```sh
python -m lab check
python -m lab check --ready
```

Plain `check` lists missing decisions. A valid but unfinished draft passes this structural check. Add `--ready` to return a nonzero exit code when the design is incomplete. Both commands also check previously recorded snapshots and run metadata.

| Status | Meaning |
| --- | --- |
| `UNCONFIGURED` | No local study. |
| `DRAFT` | A decision is missing or an edited design needs a higher revision. |
| `READY` | Required fields are present. Review the assumptions before freezing. |
| `FROZEN` | The draft matches a verified snapshot byte for byte. |

## 4. Test your implementation and freeze the plan

Use the [decision and accounting interfaces](lab/interfaces.py) with your own research code. First test small manufactured cases. Record expected results, resolve required mismatches and register the assessment method before inspecting evaluation data. Follow the [research workflow](docs/METHODS.md).

```sh
python -m lab freeze
python -m lab verify 1
```

`freeze` saves the eight design files and a manifest under `study/snapshots/1/` for revision 1. Keep the printed manifest digest in a separate trusted record. To change the design, edit the local draft and increase the revision. Revisit affected checks and keep old snapshots intact.

The manifest covers the design. Record code, input versions, environment and evidence separately in the [run form](templates/workflow/run.md). Passing verification establishes file integrity relative to your local state. It cannot establish economic validity, independent review or trading permissions.

## 5. Keep a usable history

- Append changes, issues and follow-up work to `study/WORKLOG.md`. Keep one author per task and one directory per attempt.
- Track prior exposure and failed runs. Use [structured run records](docs/RECORDS.md) if you want the CLI to check IDs, retry links and declared review status.
- Complete the [research checklist](templates/validation/coverage.md). Use the [handoff form](templates/workflow/handoff.md) to preserve scope, open issues and the next task.

## Storage and recovery

Git ignores the generated `study/` tree. A push does **not** back it up. Keep a private backup of the entire study, including empty folders, and any separate inputs. To resume in a clean checkout of the same template version, restore the whole tree before running `python -m lab check`. Do not run `init` over a restored study.

For version control of a design alone, save a reviewed copy outside `study/` in your own private repository. To use it in a new study, initialize a fresh draft and transfer only the relevant design fields, keeping the new identity. Keep raw data, private logs, account details and local settings out of shared commits.

- **Pause.** A file named `STOP` at the repository root or in `study/` blocks new writes from the CLI. Inspection remains available. Resolve outstanding work before the study owner removes the marker.
- **Interrupted writer.** If `study/.writer` remains, confirm the previous writer is no longer running. Back up the local study before removing a stale lock. Never remove an active lock.
- **Unexpected record or snapshot.** An interruption between writing files and updating `STATE.json` can leave an unregistered item. Preserve a copy outside the checked directories. Reconcile the item against the last trusted state and log the incident. Move only confirmed unregistered items out of the index or snapshots before retrying. Restore any missing registered files from a trusted backup.
- **Handoff.** Share only the reviewed files needed to reproduce the result, with a separate manifest digest. A fresh template contains no study history or authorization.
