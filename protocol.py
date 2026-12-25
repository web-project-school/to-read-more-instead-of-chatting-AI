"""Shared protocol contract for JS <-> Python bridge messages."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

DecisionType = Literal["CLOSE_TAB", "GRANT_REWARD", "CONSUME_CHANCE", "WAIT"]
VALID_DECISIONS: frozenset[str] = frozenset(
    {"CLOSE_TAB", "GRANT_REWARD", "CONSUME_CHANCE", "WAIT"}
)


# --- JS -> Python ---


@dataclass(frozen=True)
class ReminderSubmitted:
    tab_id: int
    date: str
    claimed_minutes: float
    variant_shown: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "ReminderSubmitted",
            "tab_id": self.tab_id,
            "date": self.date,
            "claimed_minutes": self.claimed_minutes,
            "variant_shown": self.variant_shown,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ReminderSubmitted:
        return cls(
            tab_id=int(data["tab_id"]),
            date=str(data["date"]),
            claimed_minutes=float(data["claimed_minutes"]),
            variant_shown=int(data.get("variant_shown", 1)),
        )


@dataclass(frozen=True)
class TabClosedByUser:
    tab_id: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "TabClosedByUser",
            "tab_id": self.tab_id,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TabClosedByUser:
        return cls(tab_id=int(data["tab_id"]))


@dataclass(frozen=True)
class ConfigRequested:
    def to_dict(self) -> dict[str, Any]:
        return {"type": "ConfigRequested"}


# --- Python -> JS ---


@dataclass(frozen=True)
class EnforceDecision:
    tab_id: int
    decision: DecisionType
    interval_minutes: int
    reward_minutes: float = 0.0
    chances_used: int = 0
    max_chances: int = 3
    next_variant: int = 1
    verified_minutes: float = 0.0
    goal_reached: bool = False
    reason: str = ""

    def __post_init__(self) -> None:
        if self.decision not in VALID_DECISIONS:
            raise ValueError(f"Invalid decision: {self.decision!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "EnforceDecision",
            "tab_id": self.tab_id,
            "decision": self.decision,
            "interval_minutes": self.interval_minutes,
            "reward_minutes": round(self.reward_minutes, 2),
            "chances_used": self.chances_used,
            "max_chances": self.max_chances,
            "next_variant": self.next_variant,
            "verified_minutes": round(self.verified_minutes, 2),
            "goal_reached": self.goal_reached,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class ConfigSynced:
    settings_subset_for_extension: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "ConfigSynced",
            "settings": self.settings_subset_for_extension,
        }


IncomingMessage = ReminderSubmitted | TabClosedByUser | ConfigRequested


def parse_incoming_message(payload: dict[str, Any]) -> IncomingMessage:
    """Parse a raw JSON dict into a typed incoming bridge message."""
    msg_type = payload.get("type")
    if msg_type == "ReminderSubmitted":
        return ReminderSubmitted.from_dict(payload)
    if msg_type == "TabClosedByUser":
        return TabClosedByUser.from_dict(payload)
    if msg_type == "ConfigRequested":
        return ConfigRequested()
    raise ValueError(f"Unknown bridge message type: {msg_type!r}")
