# StrategyLab Template

Start a trading research project with **your own instruments, strategy and evidence standards**. Describe a study, test its assumptions, freeze a design before evaluation and leave a record another researcher can check.

**[Start a study](START_HERE.md)** · [Discovery loop](docs/LOOP.md) · [Chat setup](docs/CHAT_SETUP.md) · [Design reference](docs/DESIGN.md) · [Review checklist](templates/validation/coverage.md)

## Start empty

Choose **Use this template → Create a new repository** on GitHub. Clone your copy, then run these commands from its root with Python 3.11 or newer.

```sh
python -m lab status
python -m lab init my_study
python -m lab check
```

The first command reports `UNCONFIGURED`. The second creates a local draft. The third shows which decisions are still open. Replace `my_study` with your own ID. The eight design files start without an instrument, venue, strategy, parameters, capital, fees or baseline.

The core runs offline using the Python standard library. There is no exchange client, built-in trading strategy or backtesting engine. No search, agent or schedule starts automatically.

## Find a strategy

Already have a strategy? Continue to the [design guide](docs/DESIGN.md). If the strategy is still an open question, use the [discovery loop](docs/LOOP.md). You choose the universe, development inputs, benchmark, score, threshold and budget.

```mermaid
flowchart TD
    A[Propose a candidate] --> B[Record expected outcomes]
    B --> C[Implement and test on synthetic inputs]
    C --> D{Mechanics check}
    D -->|Pass| E[Evaluate on development data]
    E --> F{Review the calculation}
    D -->|Correction| C
    F -->|Correction| C
    F -->|Valid| G{Threshold met?}
    G -->|Yes| H[Stop with a finalist for separate validation]
    G -->|No, budget remains| A
    G -->|No, budget spent| I[Stop without a selection]
```

Try the twelve-task rehearsal in a temporary folder. It uses manufactured values and leaves your own study untouched.

```sh
python -B -m tests.demo_loop
```

- **Chat workflow** · Use [one coordinator and three worker roles](docs/CHAT_SETUP.md). The researcher proposes ideas, the implementer tests them and the checker challenges the results. The guide includes four ready-to-use prompts and an optional recurring check-in.
- **Program workflow** · Supply a [trusted local Python worker](docs/LOOP.md#option-b--local-automatic-loop) to run the same queue continuously or one step at a time. Each task has a unique ID and deadline. Review vetoes, exhausted retries and a STOP marker prevent further progress.

The controller records each attempt. A qualifying score is a development result. Reserve independent data for the [validation workflow](docs/METHODS.md).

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

The tests use temporary workspaces and fictional inputs. They exercise two distinct study designs, discovery, timing, accounting, recovery and file integrity. Initialization never copies test examples into a user's study.

**Storage matters.** Git ignores `study/` by default. Back it up privately before changing computers or deleting a checkout. See the [storage and recovery guide](START_HERE.md#storage-and-recovery).

[MIT license](LICENSE)
