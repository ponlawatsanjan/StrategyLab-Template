# Analyze returns, search and read the dashboard

Start with `python -B -m tests.demo_research` from the project root. Open `outputs/demo.html` locally. The rehearsal uses generated numbers, runs two batches and leaves your study untouched. Select **A** to see why the highest return failed the drawdown check. Select **C** to inspect the finalist. Try **Drawdown**, **All measurements** and **Walk-forward windows**.

## 1. Prepare a private analysis

Run `python -m lab init my_study` once in your own copy. Copy [analysis.json](../templates/discovery/analysis.json) into `study/work/`. Fill in that private file. The engine reads chronological **net simple returns**, with 0.01 meaning 1%. Each observation must be finite and greater than −1. A price, account balance or cumulative return is a different input. Supply equal-length series on the same calendar, after applicable costs and cash-flow adjustments. Verify timestamps and eligibility upstream.

| Field | What to supply |
| --- | --- |
| `objective` | A testable question. Record data versions and the universe separately in the study log. |
| `periods_per_year`, `risk_free`, `target` | Positive integer frequency and two decimal **per-period** rates. See [the 22 measurements](STATISTICS.md). |
| `benchmark` | The reference return array for exactly the same observations. |
| `candidates` | A JSON object mapping unique trial IDs to return arrays. Trace each ID to a versioned proposal, code and input fingerprints in the [trial registry](../templates/workflow/trials.md). |
| `metric`, `direction` | A measured field to rank by, then `maximize` or `minimize`. Exact ties use ascending ID. |
| `checks` | A nonempty array of rules. Each has a metric, an inclusive operator (`>=` or `<=`) and a finite limit. Every rule must pass. Choose these before looking at results. |
| `robustness` | The [eight settings](ROBUSTNESS_ENGINE.md) for panel analysis. Set this field to `null` for basic statistics alone, including single-candidate studies. |

Here is a complete synthetic input for checking file format. The arbitrary limits demonstrate the software. Choose your own limits privately.

```json
{
  "objective": "Test the pipeline with synthetic numbers",
  "periods_per_year": 12,
  "risk_free": 0,
  "target": 0,
  "benchmark": [0, 0, 0, 0, 0, 0, 0, 0],
  "candidates": {
    "A": [0.08, -0.20, 0.18, 0.03, -0.02, 0.05, 0.07, 0.06],
    "B": [0.01, -0.01, 0.02, 0.01, -0.01, 0.02, 0.01, 0.01]
  },
  "metric": "excess_return",
  "direction": "maximize",
  "checks": [
    {"metric": "max_drawdown", "op": "<=", "limit": 0.10},
    {"metric": "stressed_return", "op": ">=", "limit": 0}
  ],
  "robustness": {
    "train": 3, "gap": 1, "test": 2, "block": 2,
    "simulations": 100, "seed": 7, "partitions": 4, "cost_stress": 0.001
  }
}
```

```sh
python -m lab analyze study/work/analysis.json
```

Open `study/reports/analysis.html`. The command scores all candidates, leaves the design unchanged and reports `COMPLETE` even if some candidates failed. Every row has its own verdict. Inspect any `BLOCKED` row before drawing conclusions. A missing required value never counts as a pass. The JSON file retains the values used in comparisons before display rounding.

The [panel diagnostics](ROBUSTNESS_ENGINE.md) add `stressed_return`, `cost_drag`, `return_vs_panel_median`, `excess_p05`, `excess_p50`, `excess_p95`, `drawdown_p50` and `drawdown_p95`. Three checks apply to the whole panel and cannot rank individual candidates. These are `pbo`, `walk_forward_excess` and `walk_forward_drawdown`. Their selection rule uses compounded training return even when your dashboard ranks by a different metric.

## 2. Run a continuous search within a budget

Copy [budget.json](../templates/discovery/budget.json) to `study/work/budget.json`. Choose a positive `batch_size`, `max_candidates`, `timeout_seconds` per provider call and a future `deadline_utc` ending in Z. For example, with the two generated series above, set both counts to 2, choose a timeout and supply your own future UTC deadline. For panel diagnostics, use at least two variants in the first batch. Prepare the budget before starting.

```sh
python -m lab search study/work/analysis.json --budget study/work/budget.json
```

The foreground controller automatically processes consecutive batches. To pause after one batch, add `--steps 1`. To resume a `READY` checkpoint, repeat the original command with the same files. No timer, account, background process or external service is needed. Keep the process running for unattended work.

- **Precomputed candidates** require exactly `max_candidates` entries. The controller reads them in ascending ID order. Choose an intentional order, for example zero-padded trial IDs.
- **Generated candidates** use an empty `candidates` object and an explicit [local provider](#3-connect-a-private-candidate-generator). Only its output supplies the candidate paths.
- After each batch the controller evaluates **all trials seen so far** together. It stops at the first qualifying batch and selects the highest-ranked passing candidate under the chosen direction. An unavailable required value blocks selection. To audit the full predeclared panel at once, set `batch_size` equal to `max_candidates`. An early stop omits unseen paths from diagnostics.
- The controller checks the deadline before dispatch and after computation. It rejects late qualification. Provider processes have a timeout. Local statistics finish their current calculation before the next stop check.
- `FINALIST` requires a separate frozen evaluation. `EXHAUSTED` means the budget ran out. `BLOCKED` or `EXPIRED` requires inspection. The latter two return exit code 1. A completed search does not restart.

Keep the script, data, assumptions and all failed tests. An adaptive search can fit the development period. Its simulated walk-forward results and overfitting diagnostics cannot undo earlier exposure. Keep the final data inaccessible until the design is frozen.

## 3. Connect a private candidate generator

```sh
python -m lab search study/work/analysis.json --budget study/work/budget.json --provider study/work/provider.py
```

Choose a trusted local Python program. It runs with your privileges, in a fresh private batch folder, using the same Python interpreter. Read one JSON object from standard input. Write exactly one JSON object to standard output. Keep each message within 1 MiB. Save detailed evidence in that folder. The runner provides no sandbox or network isolation. Keep your own adapter offline and do not leave child processes running.

The request contains `study_id`, `objective`, `count`, `observations`, `deadline_utc` and `previous` (each previous ID, score and reason). Return `{"candidates": {"unique ID": [0.01, -0.02]}}` for a request for one two-period series. Produce exactly `count` new IDs, each with `observations` aligned returns. Reject repeated ideas in your generator and retain the mapping to actual parameters and inputs. The controller cannot infer whether renamed strategies are equivalent.

See the [synthetic provider tests](../tests/test_search.py) for a working exchange. Your private generator decides how to propose, implement, fit and simulate strategies. The template does not choose a market, generate trading rules or backtest raw prices.

## 4. Inspect evidence or stop safely

Open `study/reports/search.html` and refresh after a batch. Each command prints a separate archive path containing the dashboard, `report.json` with the full panel and rules, and `report.txt` with the ranking and reasons. Earlier reports stay intact. Store these files privately. Larger panels and small batches increase disk use because each archive contains cumulative results.

The original search inputs live in `study/search/plan.json`. The checkpoint records the plan and provider digests, progress and report checksums. Keep independent backups. A fingerprint alone cannot authenticate a file. An altered plan, program or checkpoint blocks resumption. Use a fresh study for changed assumptions and log prior trials.

Create `STOP` in the project root or `study/` to halt changes. The last committed report remains available. If a provider was interrupted, the checkpoint reads `INTERRUPTED`. Reconcile the pending batch and its costs before starting a new study. The command will never silently invoke that batch twice. For a stale writer lock, follow [storage and recovery](../START_HERE.md#storage-and-recovery).

## 5. Use the reports with Review and Dot

The [six-stage queue](LOOP.md) remains responsible for proposals, synthetic checks and independent review. During evaluation, Developer 1 can run `lab analyze` with the released development inputs. Developer 2 records an independent calculation and checks the evidence. Review submits the registered score and evidence path. Approval comes from the review process. An automated screen cannot supply independent verification.

The CLI refreshes `study/reports/loop.html` after `loop submit`, `loop recover` and a completed `loop run` command. Use `python -m lab loop report` to make a new snapshot on demand. This view uses actual task results and shows pending checks, retries, vetoes and reviewed scores. A score alone cannot supply an equity curve. Use the analysis dashboard for return paths. Avoid simultaneous writers. The batch search has its own checkpoint and never claims a chat task.
