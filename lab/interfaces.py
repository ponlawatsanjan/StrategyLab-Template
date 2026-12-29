"""Offline boundaries for a user's research implementation.

Records are study-defined mappings. Pass detached, read-only snapshots across
boundaries. Frozen dataclasses alone cannot freeze a mapping's contents.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, Protocol


Record = Mapping[str, object]


@dataclass(frozen=True, slots=True)
class Observation:
    """A measurement and the first instant it was available to the policy."""

    observed_at: datetime
    available_at: datetime
    payload: Record


def _utc(instant: datetime) -> datetime:
    if instant.utcoffset() is None:
        raise ValueError("A timestamp must have an explicit UTC offset")
    return instant.astimezone(UTC)


def as_of(observations: Iterable[Observation], cutoff: datetime) -> tuple[Observation, ...]:
    """Apply an inclusive information cutoff, preserving supplied order.

    The study's clock defines ordering, gaps, revision selection and any
    stricter eligibility rules. It must apply those before calling decide.
    """
    bound = _utc(cutoff)
    eligible = []
    for row in observations:
        observed, available = _utc(row.observed_at), _utc(row.available_at)
        if observed <= bound and available <= bound:
            eligible.append(row)
    return tuple(eligible)


@dataclass(frozen=True, slots=True)
class Decision:
    decision_id: str
    output: Literal["targets", "proposals", "signals"]
    items: tuple[Record, ...]
    next_state: Record


class Strategy(Protocol):
    def decide(
        self,
        *,
        cutoff: datetime,
        observations: tuple[Observation, ...],
        account: Record | None,
        previous_state: Record,
        parameters: Record,
    ) -> Decision:
        """Derive a decision from eligible inputs without I/O or mutations."""
        ...


@dataclass(frozen=True, slots=True)
class Event:
    """A uniquely identified simulated event, optionally linked to a decision."""

    event_id: str
    decision_id: str | None
    occurred_at: datetime
    kind: str
    payload: Record


class ExecutionModel(Protocol):
    def model(
        self, *, decision: Decision, effective_at: datetime, account: Record
    ) -> tuple[Event, ...]:
        """Model accepted changes or rejections using the study's assumptions."""
        ...


class Ledger(Protocol):
    def apply(self, *, account: Record, event: Event) -> Record:
        """Return a new snapshot, applying each event ID at most once.

        A replayed ID with different content is a conflict. Preserve sufficient
        state to detect this across restarts, including any open obligations.
        """
        ...
