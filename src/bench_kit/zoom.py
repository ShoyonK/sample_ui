"""Text size (the window's font scale): 70% to 150% in steps of 10%. Standard library only."""

from __future__ import annotations

MIN_FONT_SCALE = 0.7
MAX_FONT_SCALE = 1.5
FONT_SCALE_STEP_PCT = 10
DEFAULT_FONT_SCALE = 1.0


def zoom_percent(scale: float) -> int:
    """`scale` as a whole percentage (1.0 -> 100)."""
    return int(round(scale * 100))


def step_font_scale(scale: float, step: int) -> float:
    """Moves `scale` by `step` increments of 10% within [70%, 150%]."""
    lo = int(round(MIN_FONT_SCALE * 100))
    hi = int(round(MAX_FONT_SCALE * 100))
    snapped = int(round(zoom_percent(scale) / FONT_SCALE_STEP_PCT)) * FONT_SCALE_STEP_PCT
    clamped = max(lo, min(hi, snapped + step * FONT_SCALE_STEP_PCT))
    return round(clamped / 100.0, 2)
