"""The user's preferences (theme and text size) and who to tell when they change; the container saves them."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict

from bench_kit.observable import Event
from bench_kit.zoom import DEFAULT_FONT_SCALE, MAX_FONT_SCALE, MIN_FONT_SCALE


@dataclass
class Preferences:
    dark_mode: bool = False
    font_scale: float = DEFAULT_FONT_SCALE

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Preferences":
        """Unknown keys and wrong types fall back to the defaults: preferences are cosmetic."""
        prefs = cls()
        if isinstance(data.get("dark_mode"), bool):
            prefs.dark_mode = data["dark_mode"]
        scale = data.get("font_scale")
        if isinstance(scale, (int, float)) and not isinstance(scale, bool) and \
                MIN_FONT_SCALE <= scale <= MAX_FONT_SCALE:
            prefs.font_scale = float(scale)
        return prefs

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class PreferencesState:
    def __init__(self, value: Preferences) -> None:
        self.value = value
        self.changed = Event()   # (preferences)

    def update(self, **changes: Any) -> None:
        for key, value in changes.items():
            if not hasattr(self.value, key):
                raise AttributeError(f"Unknown preference: {key}")
            setattr(self.value, key, value)
        self.changed.emit(self.value)
