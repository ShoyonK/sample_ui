"""The user's preferences (theme, text size, the station's address) and who to tell when they change; the
container saves them."""

from __future__ import annotations

import ipaddress
from dataclasses import asdict, dataclass, replace
from typing import Any, Callable, Dict

from bench_kit.observable import Event
from bench_kit.zoom import DEFAULT_FONT_SCALE, MAX_FONT_SCALE, MIN_FONT_SCALE
from station_protocol.framing import DEFAULT_PORT

DEFAULT_HOST = "127.0.0.1"


@dataclass
class Preferences:
    dark_mode: bool = False
    font_scale: float = DEFAULT_FONT_SCALE
    station_host: str = DEFAULT_HOST
    station_port: int = DEFAULT_PORT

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
        host, port = data.get("station_host"), data.get("station_port")
        if isinstance(host, str) and not address_errors(host, str(port)).get("host"):
            prefs.station_host = plain_host(host)
        if isinstance(port, int) and not isinstance(port, bool) and 1 <= port <= 65535:
            prefs.station_port = port
        return prefs

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def plain_host(host: str) -> str:
    """The host as a connection takes it: an IPv6 address typed in brackets ([::1]) without them."""
    host = host.strip()
    inner = host[1:-1] if host.startswith("[") and host.endswith("]") else ""
    return inner if _is_ipv6(inner) else host


def _is_ipv6(text: str) -> bool:
    try:
        return isinstance(ipaddress.ip_address(text), ipaddress.IPv6Address)
    except ValueError:
        return False


def address_errors(host: str, port: str) -> Dict[str, str]:
    """What's wrong with a station address as typed: {"host": ..., "port": ...}, empty when it's usable. An IPv6
    address may be typed with or without brackets; a colon anywhere else is a port, which has its own field."""
    errors: Dict[str, str] = {}
    host = host.strip()
    if not host:
        errors["host"] = "Enter the station's host name or IP address"
    elif any(c.isspace() or not c.isprintable() for c in host):
        errors["host"] = "A host name or IP address, without a port or spaces"
    elif any(c in host for c in "[]:") and not _is_ipv6(plain_host(host)):
        errors["host"] = "A host name or IP address, without a port or spaces"
    text = port.strip()
    if not text.isdigit() or not text.isascii():
        errors["port"] = "Enter a port number"
    elif not 1 <= int(text) <= 65535:
        errors["port"] = "A port is 1 to 65535"
    return errors


class PreferencesState:
    """`save` writes the preferences and says whether it could (it reports a failure itself)."""

    def __init__(self, value: Preferences, save: Callable[[Preferences], bool] = lambda _: True) -> None:
        self.value = value
        self.changed = Event()   # (preferences)
        self._save = save

    def update(self, **changes: Any) -> None:
        """Used now, and saved: the theme and text size apply even if the file can't be written."""
        self._apply(changes)
        self._save(self.value)

    def commit(self, **changes: Any) -> bool:
        """Saved first and used only once saved, for what matters only as written (the station's address, read
        when the harness starts); False if it couldn't be written, and nothing changes."""
        if not self._save(replace(self.value, **changes)):
            return False
        self._apply(changes)
        return True

    def _apply(self, changes: Dict[str, Any]) -> None:
        for key, value in changes.items():
            if not hasattr(self.value, key):
                raise AttributeError(f"Unknown preference: {key}")
            setattr(self.value, key, value)
        self.changed.emit(self.value)
