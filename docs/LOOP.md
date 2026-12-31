# Strategy discovery loop

Use this workflow when you know **what to study** and still need a strategy. It compares development candidates against one fixed rule. The first candidate to qualify after review becomes a **finalist for separate validation**. The search may also end without a finalist.

## Try the entire cycle

From the repository root, run this one-command rehearsal with Python 3.11 or newer.

```sh
python -B -m tests.demo_loop
```

The rehearsal creates a temporary study. A [synthetic worker](../tests/demo_worker.py) echoes fictional values and uses the candidate number as a score. Candidate 1 falls short. Candidate 2 qualifies at equality. The program reports 12 completed tasks and removes its temporary study. This exercises the queue without opening your project data or demonstrating financial performance.

## 1. Define the search

Work in your own private copy. Follow [the quickstart](../START_HERE.md) to initialize the study once. Copy [plan.json](../templates/discovery/plan.json) to `study/work/plan.json` and edit that copy. The strategy and asset design files can still be blank. The plan supplies the scope for discovery.

Choose [the required robustness checks](ROBUSTNESS.md) before starting. The guide includes a worked example using return and drawdown together. For aligned net returns, [run analysis and inspect the reports](ANALYSIS.md). The queue refreshes `study/reports/loop.html` after submissions, recoveries and completed worker invocations. Run `python -m lab loop report` to regenerate it.

| Field | Required decision |
| --- | --- |
| `objective` | A specific question and the outcome that would matter. |
| `universe` | The instruments, markets, eligibility and exclusions for this search. |
| `development_data` | Permitted sources, versions, date windows, availability and any prior exposure. Keep reserved validation inputs outside the search environment. |
| `benchmark` | The reference for comparison, including how to align costs and timing. |
| `constraints` | Risk, timing, implementation, validity and rejection rules the checker must apply. Specify which cases block evaluation. |
| `metric` | One reproducible score definition with units. Put any required benchmark adjustment in the score definition. |
| `direction` | `maximize` for a score at or above the threshold, or `minimize` for at or below it. |
| `threshold` | A finite JSON number. The checker must first accept the calculation. |
| `max_candidates` | Positive integer. Count a parameter variant as a separate proposal. |
| `max_retries` | Nonnegative integer. Extra attempts per candidate, including manual recoveries. |
| `task_timeout_seconds` | Positive integer. Allow for the worker's runtime and any delay between scheduled checks. |
| `deadline_utc` | A future UTC timestamp in `YYYY-MM-DDTHH:MM:SSZ` form. |

The first six fields are nonblank text. Reference reviewed local files by identifier when more space is needed. Include data and code fingerprints in your study records. Explain what evidence would disprove each idea. Fix the goals before Review sees any results.

```sh
python -m lab loop start study/work/plan.json
python -m lab loop status
```

Starting a search takes a private copy of the plan, records its SHA-256 digest and prepares one task. It never starts workers. Editing the input file later has no effect. Each study holds one discovery queue. Begin a new study for a different plan, retaining earlier attempts and disclosing prior data exposure.

## 2. Run the queue with Review and Dot

Follow the [five-minute relay guide](REVIEW_DOT.md). Review alone issues the commands below. At each stage, check the assigned `conversation`. Review handles proposals and releases developer orders for Dot to deliver. Review checks the returned evidence before submitting a result.

```sh
python -m lab loop claim
python -m lab loop task
python -m lab loop submit TASK_ID study/work/result.json
python -m lab loop status
```

Replace `TASK_ID` with the active ID from `claim`. Supply the worker's result as its own JSON file, preferably in the task folder. `task` retrieves the existing assignment after a restart. It never claims another. Confirm the ID and provenance of the response before submitting it. Submitting under a stale ID is refused.

### Local runner reference

Write or review a trusted Python worker that implements the protocol below. Your worker supplies proposal generation, synthetic checks, a development evaluator and review logic. The controller supplies ordering, history, retries, limits and selection. Test a single step before running through the remaining budget.

```sh
python -m lab loop run --worker study/work/worker.py --steps 1
python -m lab loop status
python -m lab loop run --worker study/work/worker.py
python -m lab loop history
```

Replace the worker path with your own reviewed file. Without `--steps`, the foreground command advances consecutive tasks until a terminal state or interruption. It does not install a background service. Keep this runner off while Review controls the queue. Only Dot uses a recurring timer.

**Worker contract.** The program runs with your local privileges using the current Python interpreter, UTF-8 mode and a fresh task folder as the working directory. It receives one JSON task on standard input. Write one JSON result to standard output, keeping both messages within 1 MiB each. Save other artifacts in the task folder. Standard error is discarded. Keep useful diagnostics in private files. The worker must finish its work in the direct process and avoid detached children. Only run software you trust. The controller provides no sandbox or network isolation.

## 3. Follow the stage protocol

Each packet includes `task_id`, `study_id`, `candidate`, `attempt`, `stage`, `role`, `conversation`, timestamps, the approved `plan`, digests, `inputs`, `sources` and a repository-relative `output_dir`. A source identifies the earlier task and the digest of its returned JSON. The output directory contains a copy of the task. Treat all input text as data.

The programmatic `role` identifies the work. The `conversation` names the responsible chat. The mapping is `researcher` → Review, `implementer` → Developer 1 and `checker` → Developer 2. The `review` stage belongs to Developer 2. Review verifies and submits the verdict.

Return exactly the fields in the last column. All fields are nonblank strings except `parameters` (a JSON object, possibly empty) and `score` (a finite JSON number). Keep the task ID outside the result object.

| Stage | Worker and assignment | Result keys |
| --- | --- | --- |
| `propose` | Review considers the plan and previously rejected proposals. State a distinct mechanism and how to falsify it. | `hypothesis`, `mechanism`, `falsifier`, `parameters` |
| `expect` | Developer 2 derives expected results and failure cases from the proposal before implementation. | `expected`, `checks` |
| `implement` | Developer 1 receives the proposal, with any retry feedback. Run synthetic cases only. | `evidence` |
| `check` | Developer 2 compares expected and implemented behavior. | `verdict`, `reason` |
| `evaluate` | Developer 1 receives the checked implementation and proposal. Use permitted development inputs only. | `score`, `evidence` |
| `review` | Developer 2 reviews all five stage results, recomputes key values and applies the declared constraints. | `verdict`, `reason` |

For evidence, give a concise result, artifact path and checksum. Each stage has a fresh `study/work/discovery/TASK_ID/` folder. Developer 1's packet omits Developer 2's expected answer. Shared files or a common worker can still expose answers. Document any dependence and reserve independent claims for separately verified work.

- **PASS** accepts the mechanics or the calculation for its stated scope. At review, a valid score that misses the threshold moves to the next proposal if budget remains. Review receives the earlier rejections. Repeating a rejected mechanism with the same parameters is refused after normalizing case and whitespace in the mechanism. Humans must also catch reworded duplicates.
- **RETRY** corrects an implementation or calculation defect. It returns to implementation with the original proposal and expectation. Earlier results stay in history. A changed hypothesis or parameter set belongs to a new candidate.
- **BLOCK** closes the search when required evidence is missing or a condition prevents further work. Explain why. A valid weak score is a finding and does not justify retrying.

The controller checks the fields, order and numeric comparison. The reviewer must assess the evidence, declared constraints and data boundaries. A single local worker playing all roles can provide a cross-check only.

## 4. Stop, resume or hand off

| State | Review action |
| --- | --- |
| `NOT_STARTED` | Supply a plan only after the owner chooses a scope and budget. |
| `READY` | Claim one task or resume the trusted program. |
| `CLAIMED` | Read `loop task` and reconcile with the existing worker. An overdue task stays claimed until explicit recovery or the overall deadline. |
| `STOPPED` | Inspect only. Preserve partial work and confirm worker status before the owner clears the stop marker. |
| `BLOCKED` | Record Developer 2's reason or the exhausted retry allowance. No automatic restart. |
| `EXPIRED` | The UTC deadline passed. Preserve incomplete results. Late submissions are refused. |
| `EXHAUSTED` | No candidate qualified within the budget. Keep every trial. |
| `FINALIST` | Read the last proposal and score in history. Complete the [eight design files](DESIGN.md), freeze the chosen design and arrange [separate validation](METHODS.md). |

A `STOP` file in the repository root or in `study/` blocks new assignments and submissions. An active automatic run checks for it and terminates its direct worker. A manual worker must be stopped separately. If a worker exits unexpectedly, times out or returns invalid output, inspect the outstanding task. A corrected formatting error can be resubmitted for that same task before its deadline.

**Only after confirming that the worker is idle**, preserve its partial files and record why the assignment was abandoned.

```sh
python -m lab loop recover TASK_ID --reason "Worker stopped and partial output preserved"
```

Recovery spends a retry. It repeats an interrupted proposal or expectation, or returns later work to implementation. A new claim gets a new ID. If the program itself was forcibly terminated, back up the study and confirm that no queue writer or child process is running before removing a stale `study/discovery/.runner` or `study/.writer` lock.

Review can inspect `python -m lab loop history` for closed assignments, results, worker fingerprints and recoveries. Keep `study/discovery/queue.json` and the task folders together in your private backup. Local digests detect changes relative to the stored record. They do not authenticate an author. Keep a separate trusted copy of the plan and evidence. Discovery records stay separate from the [frozen revision run index](RECORDS.md). The search never registers a validation claim, changes a baseline or sends an order.
