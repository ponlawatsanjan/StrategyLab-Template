# Optional run records

Use a JSON record to register one attempt against a frozen design. Keep commands, results, limitations and supporting evidence in the [run report](../templates/workflow/run.md) and [review](../templates/workflow/review.md).

## Register an attempt

1. Run `python -m lab status` from the repository root to find the frozen revision used for this attempt.
2. Copy [the blank form](../templates/workflow/record.json) to a new file such as `study/work/attempt.json`. Edit the copy. Keep all nine keys and fill every field except `retry_of` on a first attempt.
3. Register the edited file, then check the study.

```sh
python -m lab record study/work/attempt.json
python -m lab check
```

## Fields

Use IDs of 1–56 characters starting with an ASCII letter. Continue with ASCII letters, digits, underscores or hyphens. Avoid reserved device names and IDs that differ only by case.

| Field | Value |
| --- | --- |
| `run_id` | A new ID for every attempt, including failed or interrupted runs. |
| `trial_id` | An ID shared by attempts at the same candidate and revision. Start a new trial when the revision changes. |
| `revision` | The integer number of the frozen design used. |
| `retry_of` | JSON `null` for the first attempt. For a retry, enter the most recent run ID for that trial. |
| `dataset_id` | A stable ID for the same data across trials and revisions. Document versions and overlapping windows in the [exposure log](../templates/validation/exposure.md). |
| `prior_exposure` | `KNOWN`, `UNKNOWN` or `UNSEEN`. A previously registered dataset ID cannot be declared `UNSEEN` again. |
| `outcome` | `COMPLETED`, `FAILED` or `INTERRUPTED`. A completed analysis may have an adverse result. |
| `review` | `PENDING`, `SELF_REVIEWED`, `CROSS_CHECK` or `INDEPENDENT`. Disclose shared inputs and prior access. |
| `claim` | `NONE`, `INDEPENDENT_REVIEW` or `UNSEEN_VALIDATION`. The latter two require `COMPLETED` and `INDEPENDENT`. Unseen validation also requires `UNSEEN`. |

## What the checks establish

`record` checks the existing registry and the referenced revision, writes a new file under `study/runs/index/` and appends its ID and SHA-256 digest to `study/STATE.json`. Preserve previous entries. Record later review findings separately. Use a retry only for a new attempt.

`status` and `check` compare registry files with local state and recheck the records in order. `verify REVISION` checks a single design snapshot. Keep an independently stored copy of the state if you need an external reference.

Review independence and prior exposure are declarations. The tool cannot detect the same data under a new ID, inspect access history outside the registry or establish the validity of a result. Registration grants no approval or trading authority.
