# Research workflow

Start with a question and an observation that would change your mind. A study can finish with no baseline selected.

For a search across possible strategies, use the [development loop](LOOP.md) and [role prompts](CHAT_SETUP.md). Its history is part of your selection record. Report the search budget, rejected proposals, retried calculations, stopping rule and prior data exposure when evaluating the finalist.

## Where to keep the records

Follow [the quickstart](../START_HERE.md) to initialize your study. Keep the blank forms in `templates/` unchanged. Copy the forms you need to your local study and replace each placeholder in the suggested paths with a unique ID.

| Record | Suggested destination |
| --- | --- |
| [Task assignment](../templates/workflow/task.md) | `study/tasks/<task>.md` |
| [Review release](../templates/workflow/release.md) | `study/tasks/releases/<order>.md` |
| [Dot delivery receipt](../templates/workflow/delivery.md) | `study/work/relay/<order>.md` |
| [Robustness scorecard](../templates/validation/scorecard.md) | `study/reviews/<candidate>-scorecard.md` |
| [Trial registry](../templates/workflow/trials.md) | `study/runs/trials.md` |
| [Data exposure](../templates/validation/exposure.md) | `study/reviews/exposure.md` |
| [Run record](../templates/workflow/run.md) | `study/runs/<run>/record.md` |
| [Review](../templates/workflow/review.md) | `study/reviews/<review>.md` |
| [Coverage checklist](../templates/validation/coverage.md) | `study/reviews/<revision>-coverage.md` |
| [Decision](../templates/workflow/decision.md) | `study/reviews/<decision>.md` |
| [Work log entry](../templates/workflow/worklog.md) | Append to `study/WORKLOG.md` |
| [Handoff](../templates/workflow/handoff.md) | `study/reviews/<handoff>.md` |

These Markdown records are for people. For optional consistency checks on structured records, see [JSON records](RECORDS.md). Reviewers assess the evidence and decide which claims it supports.

## 1. Define the claim

Use the [robustness guide](ROBUSTNESS.md) to choose applicable tests. For a scheduled team workflow see [Review and Dot](REVIEW_DOT.md).

Choose an instrument or universe, a decision rule and a benchmark. Record failure criteria, a meaningful effect size and the tests that would support a conclusion. Log what each researcher already knows about the evaluation data, including exposure through summaries.

Use a signal-only study when the question concerns predictions or rankings. If execution and accounting are inapplicable, give a reason in each corresponding design file. To make portfolio performance claims, define costs, execution, accounting and valuation.

## 2. Test the mechanics

Start with small synthetic observations whose expected results you can work out by hand. Keep the expected sequence and the implementation output separate.

- Distinguish observation time, first availability, decision cutoff and effective time. Change future values and check that earlier decisions remain identical. Show that the test catches a deliberately future-reading decision. Record branches the test never exercised.
- For a ledger, test duplicate and late events, incomplete processing and restart. Compare ownership, pending obligations, positions, fees and cash after each event. Compare the final state with a continuous run.
- Preserve missing fields and the first mismatch. An unresolved failure in a required check blocks conclusions that depend on it.

**Worked example.** A synthetic ledger starts with 10 units. One fee of 1 unit is reported twice under the same event ID. A closing balance of 8 exposes double counting. Keep that failed attempt. A corrected run ending at 9 agrees with the expected ledger. If the predeclared benchmark ends at 10, the corrected result is valid for this case and adverse against that benchmark.

## 3. Freeze the design before assessment

Register the candidate set, windows, data versions, metric definitions, selection rule, cost assumptions and expected checks. For walk-forward evaluations, record training and evaluation boundaries and any overlap. Identify the inputs reserved for later validation.

Use `python -m lab check` to inspect draft errors and missing fields. Run `python -m lab freeze` once the design is ready. Use `python -m lab verify REVISION` with the saved revision to check its integrity. Record code revisions, input digests, commands and runtime versions separately. A matching design manifest alone cannot establish that the calculation is correct or that data stayed unseen.

## 4. Run and retain the evidence

Use your own research implementation. Give each distinct candidate a trial ID and each attempt a run ID. Link each retry to the most recent attempt under that trial, preserving failed and interrupted runs. Record all exclusions and their timing. Count related variations when assessing selection effects and explain any dependence among trials.

Label evidence by its origin. Synthetic tests exercise specified behavior. Historical replays depend on their cost, timing and fill assumptions. If you have external demonstration evidence, document its scope and reconcile it separately. Limit claims about market response and execution quality to what the evidence measures.

## 5. Review and decide

**Solo review.** Save expectations before comparing your own outputs. Label the review `SELF_REVIEWED` and leave any independent requirement open.

**Team review.** Assign one writer to each task in a unique `study/work/<task>/` folder. Give the checker the design and permitted inputs. Have them record their independently derived expectations, their checksum and the time before seeing the producer's results. The reviewer then compares both records against the declared tolerances. Disclose shared code or prior access. A second person or assistant working from the producer's answer can cross-check it, but cannot supply a blind reconstruction.

Use the 14 coverage questions to record tested scope, evidence and open issues. Explain why any area is inapplicable. Separate the validity of the calculation from the direction and uncertainty of the result. Record the decision, including alternatives and limitations. Keep former revisions and reopen affected checks after any material change.

## 6. Protect independent validation

Record when the candidate became fixed, who held the assessment data, what was withheld and when access first occurred. A period omitted from fitting may already have influenced design. If you revise a candidate after seeing its assessment, retain that history and reserve separate data for any new claim of unseen validation. When isolation is uncertain, leave the claim open.

## Interruptions and handoff

Respect `STOP` at the repository root or in `study/`. While it exists, limit work to inspection. Treat partial results as provisional. After the owner resumes work, check the revision, inputs, last processed event and saved state before continuing. If the checkpoint cannot be reconciled, keep the partial run and begin a separate attempt.

The CLI maintains the current state in `study/STATE.json`. Append decisions and corrections to the work log. For a handoff, list the reviewed files, digests, reproducible commands, unresolved questions, owners and next unclaimed task. Include only material the recipient may access. Keep credentials, personal paths, raw account records and restricted data out of the package.
