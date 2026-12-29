"""Consistency checks for optional local run metadata. No evidence is inferred."""

from .contracts import valid_id

FIELDS = {
    "run_id", "trial_id", "revision", "retry_of", "dataset_id",
    "prior_exposure", "outcome", "review", "claim",
}


def validate_record(record, previous, revisions):
    """Reject ambiguous IDs, lost retry history and unsupported review claims."""
    if not isinstance(record, dict) or set(record) != FIELDS:
        raise ValueError("Record must contain exactly: " + ", ".join(sorted(FIELDS)))
    for key in ("run_id", "trial_id", "dataset_id"):
        if not valid_id(record[key]):
            raise ValueError(f"Invalid {key}. Use a short internal ID.")
        if any(row[key] != record[key] and row[key].lower() == record[key].lower()
               for row in previous):
            raise ValueError(f"{key} differs only in case from an existing ID.")
    rev = record["revision"]
    if type(rev) is not int or str(rev) not in revisions:
        raise ValueError("Record must reference a frozen revision.")
    if any(row["run_id"] == record["run_id"] for row in previous):
        raise ValueError("Run ID already recorded. Use a new ID for each attempt.")
    attempts = [row for row in previous if row["trial_id"] == record["trial_id"]]
    if attempts:
        last = attempts[-1]
        if record["retry_of"] != last["run_id"] or rev != last["revision"]:
            raise ValueError("Link a retry to the last run of the same trial and revision.")
    elif record["retry_of"] is not None:
        raise ValueError("A first attempt must have retry_of set to null.")
    choices = {
        "outcome": ("COMPLETED", "FAILED", "INTERRUPTED"),
        "prior_exposure": ("KNOWN", "UNKNOWN", "UNSEEN"),
        "review": ("PENDING", "SELF_REVIEWED", "CROSS_CHECK", "INDEPENDENT"),
        "claim": ("NONE", "INDEPENDENT_REVIEW", "UNSEEN_VALIDATION"),
    }
    for key, allowed in choices.items():
        if record[key] not in allowed:
            raise ValueError(f"Invalid {key}. Choose one of {', '.join(allowed)}.")
    if record["prior_exposure"] == "UNSEEN" and any(
        row["dataset_id"] == record["dataset_id"] for row in previous
    ):
        raise ValueError("Dataset previously recorded. Disclose prior exposure.")
    if record["claim"] != "NONE":
        if record["review"] != "INDEPENDENT" or record["outcome"] != "COMPLETED":
            raise ValueError("This claim requires a completed run and independent review.")
        if record["claim"] == "UNSEEN_VALIDATION" and record["prior_exposure"] != "UNSEEN":
            raise ValueError("Unseen validation requires a previously unseen dataset.")
