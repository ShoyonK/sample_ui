"""What the GUI knows about the station: the link, the station's identity, every position's facts, and which
position this window works on. Services write it; ViewModels read it and listen to `changed`."""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from bench_kit.observable import Event
from debug_harness.models.config import HarnessConfig
from debug_harness.models.station import OPEN, PositionFacts, StationInfo


class StationState:
    def __init__(self, position: int = 1) -> None:
        self.changed = Event()
        self.connected = False
        self.info: Optional[StationInfo] = None
        self.position = position
        self.recovering = False
        self._facts: Dict[int, PositionFacts] = {}
        self._session_configs: Dict[int, HarnessConfig] = {}   # the config each session this window opened has

    @property
    def facts(self) -> Optional[PositionFacts]:
        """The working position's facts; None until the first status arrives."""
        return self._facts.get(self.position)

    @property
    def session_config(self) -> Optional[HarnessConfig]:
        """The configuration pinned by the working position's open session, when this window opened it."""
        facts = self.facts
        if facts is None or facts.session is None or facts.session.state != OPEN:
            return None
        return self._session_configs.get(self.position)

    def set_session_config(self, position: int, config: Optional[HarnessConfig]) -> None:
        if config is None:
            self._session_configs.pop(position, None)
        else:
            self._session_configs[position] = config
        self.changed.emit()

    def set_connected(self, info: StationInfo) -> None:
        self.connected, self.info = True, info
        self.changed.emit()

    def set_facts(self, positions: Tuple[PositionFacts, ...]) -> None:
        self._facts = {p.position: p for p in positions}
        self.changed.emit()

    def set_position(self, position: int) -> None:
        if position != self.position:
            self.position = position
            self.changed.emit()

    def set_recovering(self, recovering: bool) -> None:
        if recovering != self.recovering:
            self.recovering = recovering
            self.changed.emit()
