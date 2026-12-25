"""Policy engine that determines tab enforcement decisions and next intervals."""

from __future__ import annotations

import math

from backend.honesty_verifier import HonestyVerifier
from backend.models import DailyProgress, DecisionEnvelope
from backend.settings import Settings


class TabPolicyEngine:
    """Single responsibility: issue the policy decision and next reminder interval."""

    def __init__(self, verifier: HonestyVerifier | None = None) -> None:
        self._verifier = verifier or HonestyVerifier()

    def decide(
        self,
        claimed: float,
        actual: float,
        progress: DailyProgress,
        settings: Settings,
    ) -> DecisionEnvelope:
        goal_reached = actual >= settings.daily_goal_minutes

        # 1. Honesty check — over-claiming closes the tab immediately.
        if not self._verifier.is_honest(
            claimed, actual, settings.honesty_tolerance_minutes
        ):
            return DecisionEnvelope(
                decision="CLOSE_TAB",
                next_interval_minutes=settings.default_reminder_interval_minutes,
                next_chances_used=progress.chances_used,
                goal_reached=goal_reached,
                reward_minutes=actual if goal_reached else 0.0,
                reason=(
                    f"Claimed {claimed:.1f} min, but verified reading time is "
                    f"{actual:.1f} min (tolerance {settings.honesty_tolerance_minutes:.1f} min)."
                ),
            )

        # 2. Reward — daily goal reached slows reminders down.
        if goal_reached:
            return DecisionEnvelope(
                decision="GRANT_REWARD",
                next_interval_minutes=settings.reward_reminder_interval_minutes,
                next_chances_used=progress.chances_used,
                goal_reached=True,
                reward_minutes=actual,
                reason=(
                    f"Daily goal reached ({actual:.1f}/{settings.daily_goal_minutes:.1f} min)."
                ),
            )

        # 3. Chances — consume one chance; close tab once max_chances is reached.
        next_chances = progress.chances_used + 1
        grace_interval = max(1, int(math.ceil(settings.grace_interval_minutes)))
        if next_chances >= settings.max_chances:
            return DecisionEnvelope(
                decision="CLOSE_TAB",
                next_interval_minutes=grace_interval,
                next_chances_used=next_chances,
                goal_reached=False,
                reward_minutes=0.0,
                reason=f"All {settings.max_chances} chances used before reaching daily goal.",
            )

        return DecisionEnvelope(
            decision="CONSUME_CHANCE",
            next_interval_minutes=grace_interval,
            next_chances_used=next_chances,
            goal_reached=False,
            reward_minutes=0.0,
            reason=f"Chance {next_chances}/{settings.max_chances} used.",
        )
