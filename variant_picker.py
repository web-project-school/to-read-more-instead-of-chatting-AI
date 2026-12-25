"""Pick the next reminder visual variant without immediate repetition."""

from __future__ import annotations

import random


class ReminderVariantPicker:
    """Single responsibility: return a variant ID in [1, total_variants] != previous."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()

    def next_variant(self, previous_variant: int, total_variants: int) -> int:
        if total_variants <= 1:
            return 1
        candidates = [v for v in range(1, total_variants + 1) if v != previous_variant]
        return self._rng.choice(candidates)
