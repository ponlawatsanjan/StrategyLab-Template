# StrategyLab Template

Start a trading research project with **your own instruments, strategy and evidence standards**. Describe a study, test its assumptions, freeze a design before evaluation and leave a record another researcher can check.

**[Start a study](START_HERE.md)** · [Dashboard and automatic search](docs/ANALYSIS.md) · [Robustness tests](docs/ROBUSTNESS.md) · [Five-minute Dot relay](docs/REVIEW_DOT.md) · [Discovery loop](docs/LOOP.md) · [Design reference](docs/DESIGN.md)

## Start empty

The template has one release, **`latest`**. Record the exact commit or archive checksum in your private study log so you can reproduce your starting point after the next update.

Choose **Use this template → Create a new repository** on GitHub. Clone your copy, then run these commands from its root with Python 3.11 or newer.

```sh
python -m lab status
python -m lab init my_study
python -m lab check
```

The first command reports `UNCONFIGURED`. The second creates a local draft. The third shows which decisions are still open. Replace `my_study` with your own ID. The eight design files start without an instrument, venue, strategy, parameters, capital, fees or baseline.

The core runs offline using the Python standard library. There is no exchange client, built-in trading strategy or backtesting engine. No search, agent or schedule starts automatically.

## Try the dashboard

```sh
python -B -m tests.demo_research
```

Open **`outputs/demo.html`**. The rehearsal compares four generated return paths, rejects the highest return for breaching a drawdown limit and selects a finalist after two batches. Filter by outcome, switch from growth to drawdown and inspect every rule. The demo leaves your private study untouched.

| Goal | Tool |
| --- | --- |
| Calculate 22 performance and risk measures | [Statistics and definitions](docs/STATISTICS.md) |
| Run walk-forward selection, Monte Carlo block resampling, stress tests and overfitting checks | [Panel diagnostics](docs/ROBUSTNESS_ENGINE.md) |
| Compare candidates once or keep testing within a budget | [Analysis and automatic search](docs/ANALYSIS.md) |
| Inspect rankings, progress, failures and evidence | [Offline dashboards, JSON and text reports](docs/ANALYSIS.md#4-inspect-evidence-or-stop-safely) |

Use aligned net returns from your own evaluator or connect a trusted local candidate generator. The template leaves the asset, strategy, benchmark, thresholds and search budget to you.

## Find a strategy

Already have a strategy? Continue to the [design guide](docs/DESIGN.md). If the strategy is still an open question, use the [discovery loop](docs/LOOP.md). You choose the universe, development inputs, benchmark, score, threshold and budget.

**Choose what counts as robust before starting.** The [testing guide](docs/ROBUSTNESS.md) explains which measurements fit different studies, how to check uncertainty and selection bias, and how multiple requirements can determine one score. The [blank scorecard](templates/validation/scorecard.md) records the rules.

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

Try the discovery loop and a two-rule scorecard in temporary folders. Both use manufactured values and leave your study untouched.

```sh
python -B -m tests.demo_loop
python -B -m tests.test_scorecard
```

## Run the five-minute relay

Follow the [setup guide and rehearsal](docs/REVIEW_DOT.md). Use four conversations in one private project.

| Chat | Responsibility |
| --- | --- |
| [Review](templates/roles/review.md) | Propose a candidate, claim one stage, release work and verify each result. |
| [Developer 1](templates/roles/developer-1.md) | Implement the candidate and evaluate it on approved development inputs. |
| [Developer 2](templates/roles/developer-2.md) | Record expectations first, then check the implementation and independently recompute the score. |
| [Dot](templates/roles/dot.md) | Every five minutes, deliver new orders to idle developers and return completed work to Review. |

Only Dot needs a timer. Enable it privately after confirming access and testing delivery. Review advances the queue as results arrive. A busy developer keeps working across checks. A valid result below target leads to a new proposal while budget remains. A stop marker pauses work.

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
| Decide what evidence is missing | [14 research questions](templates/validation/coverage.md) and [statistical methods](docs/ROBUSTNESS.md) |
| Work alone or with independent reviewers | [Methods](docs/METHODS.md) and [handoff](templates/workflow/handoff.md) |
| Give an assistant the project context | [Instructions for contributors and agents](AGENTS.md) |

## Verify the template

```sh
python -B -m unittest discover -v
```

The tests use temporary workspaces and fictional inputs. They exercise two distinct study designs, discovery, timing, accounting, recovery and file integrity. Initialization never copies test examples into a user's study.

**Storage matters.** Git ignores `study/` by default. Back it up privately before changing computers or deleting a checkout. See the [storage and recovery guide](START_HERE.md#storage-and-recovery).

[MIT license](LICENSE)
