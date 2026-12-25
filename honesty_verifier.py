"""Verify honesty of claimed reading minutes against actual measured minutes."""

from __future__ import annotations


class HonestyVerifier:
    """Single responsibility: compare claimed vs actual time within tolerance."""

    def is_honest(
        self,
        claimed_minutes: float,
        actual_minutes: float,
        tolerance: float,
    ) -> bool:
        if claimed_minutes < 0:
            return False
        return claimed_minutes <= actual_minutes + tolerance
