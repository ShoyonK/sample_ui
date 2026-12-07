"""User settings: preferences, hardware config, and problems found in a settings file."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Any, Dict, Optional

from sibench_ui.core.formatting import ValueFormat
from sibench_ui.models.station import RpcAddress

# Zoom limits and step size (70% to 150% in 10% increments), shared by View menu, Settings, Ctrl+scroll and shortcuts.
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


@dataclass
class Preferences:
    """~/.sibench/preferences.json."""
    value_format: str = ValueFormat.HEX.value
    auto_read_on_click: bool = True
    show_secure_peripherals: bool = False
    confirm_critical_writes: bool = True
    dark_mode: bool = False
    last_position: int = 1
    watch_density: str = "compact"   # "large": bigger values on the Watch page, readable from the bench
    font_scale: float = DEFAULT_FONT_SCALE

    @property
    def format(self) -> ValueFormat:
        try:
            return ValueFormat(self.value_format)
        except ValueError:
            return ValueFormat.HEX

    def to_json(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, data: Any) -> "Preferences":
        """Preferences from the file's dict; unknown keys are dropped and anything that isn't a dict gives defaults."""
        if not isinstance(data, dict):
            return cls()
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class HardwareConfig:
    """~/.sibench/hardware_config.json (req 32)."""
    rpc_host: str = "localhost"
    rpc_port: int = 10001
    rpc_timeout: int = 5
    dut_position: int = 1
    rpc_override: bool = False  # off: the station's workspace config decides the address

    @property
    def rpc(self) -> Optional[RpcAddress]:
        """What to send with dut.connect and dut.probe: None means "use the workspace config"."""
        return RpcAddress(self.rpc_host, self.rpc_port) if self.rpc_override else None

    @classmethod
    def from_json(cls, raw: Any) -> "HardwareConfig":
        """The config from the file's dict; numbers that don't parse keep their defaults."""
        config = cls()
        if isinstance(raw, dict):
            config.rpc_host = str(raw.get("rpc_host", config.rpc_host))
            config.rpc_override = bool(raw.get("rpc_override", False))
            for key in ("rpc_port", "rpc_timeout", "dut_position"):
                try:
                    setattr(config, key, int(raw.get(key, getattr(config, key))))
                except (TypeError, ValueError):
                    pass
        return config

    def to_json(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Problem:
    """One entry skipped while loading a settings file."""
    source: str   # file name, e.g. ".sibench/actions.json"
    where: str    # path inside it, e.g. "lpmode_on.operations.0.value"
    message: str

    def __str__(self) -> str:
        return f"{self.source}: {self.where}: {self.message}" if self.where else f"{self.source}: {self.message}"
