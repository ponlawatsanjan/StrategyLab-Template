# StrategyLab Template

Start a trading research project with **your own instruments, strategy and evidence standards**. Describe a study, test its assumptions, freeze a design before evaluation and leave a record another researcher can check.

**[Start a study](START_HERE.md)** · [Design reference](docs/DESIGN.md) · [Research workflow](docs/METHODS.md) · [Review checklist](templates/validation/coverage.md)

## Start empty

Choose **Use this template → Create a new repository** on GitHub. Clone your copy, then run these commands from its root with Python 3.11 or newer.

```sh
python -m lab status
python -m lab init my_study
python -m lab check
```

The first command reports `UNCONFIGURED`. The second creates a local draft. The third shows which decisions are still open. Replace `my_study` with your own ID. The eight design files start without an instrument, venue, strategy, parameters, capital, fees or baseline.

Everything runs offline using the Python standard library. There is no exchange client, built-in trading strategy or backtesting engine. The template provides interfaces and checks for research code you write or integrate.

## How research fits together

```mermaid
flowchart LR
    data[Observations] --> clock[Availability cutoff]
    clock --> policy[Your strategy]
    policy -->|Targets or proposals| model[Execution model]
    model -->|Events| ledger[Ledger]
    ledger -->|Account state| policy
    policy -->|Signals| review[Evaluation and review]
    ledger --> review
    design[Frozen design] --> review
```

A signal study can stop at evaluating predictions. A portfolio study also needs rules for execution, accounting, timing and valuation. Both can retain failed attempts and document a decision to select no baseline.

| Goal | Start here |
| --- | --- |
| Specify a study | [Eight blank files](templates/design/) and the [field guide](docs/DESIGN.md) |
| Implement a decision rule | [Python interfaces](lab/interfaces.py) and [synthetic tests](tests/test_interfaces.py) |
| Record trials and data exposure | [Forms](templates/workflow/) and [optional run metadata](docs/RECORDS.md) |
| Work alone or with independent reviewers | [Methods](docs/METHODS.md) and [handoff](templates/workflow/handoff.md) |
| Give an assistant the project context | [Instructions for contributors and agents](AGENTS.md) |

## Verify the template

```sh
python -B -m unittest discover -v
```

The tests use temporary workspaces and fictional inputs. They exercise both a multi-instrument study and an expiring contract, along with timing, accounting, recovery and file integrity. The CLI never loads these examples into a user's study.

**Storage matters.** Git ignores `study/` by default. Back it up privately before changing computers or deleting a checkout. See the [storage and recovery guide](START_HERE.md#storage-and-recovery).

[MIT license](LICENSE)
