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
        # the config of each session this window opened, by position: (the station's session id, its config)
        self._session_configs: Dict[int, Tuple[str, HarnessConfig]] = {}

    @property
    def facts(self) -> Optional[PositionFacts]:
        """The working position's facts; None until the first status arrives."""
        return self._facts.get(self.position)

    def facts_for(self, position: int) -> Optional[PositionFacts]:
        """Any position's facts; None until the first status arrives."""
        return self._facts.get(position)

    @property
    def session_config(self) -> Optional[HarnessConfig]:
        """The configuration the working position's open session was opened with: this window's, or the station's
        (session.info) for one opened elsewhere or before this window heard of it (SessionService adopts it)."""
        facts = self.facts
        if facts is None or facts.session is None or facts.session.state != OPEN:
            return None
        pinned = self._session_configs.get(self.position)
        # another session (one that opened while this window wasn't connected, say) isn't the one it opened
        return pinned[1] if pinned is not None and pinned[0] == facts.session.session_id else None

    def set_session_config(self, position: int, config: Optional[HarnessConfig]) -> None:
        """The session open at `position` now is the one this window opened with `config` (None: forget it)."""
        session = self.session_id(position)
        if config is None or not session:
            self._session_configs.pop(position, None)
        else:
            self._session_configs[position] = (session, config)
        self.changed.emit()

    def adopt_session_config(self, position: int, session_id: str, config: HarnessConfig) -> None:
        """The station says the session `session_id` was opened with `config`; dropped if it has ended since."""
        if session_id and self.session_id(position) == session_id:
            self._session_configs[position] = (session_id, config)
            self.changed.emit()

    def session_id(self, position: int) -> str:
        """The station's id of the session at this position, "" for none: a plan made in one isn't for another."""
        facts = self._facts.get(position)
        return facts.session.session_id if facts is not None and facts.session is not None else ""

    def set_connected(self, info: StationInfo) -> None:
        self.connected, self.info = True, info
        self.changed.emit()

    def set_facts(self, positions: Tuple[PositionFacts, ...]) -> None:
        self._facts = {p.position: p for p in positions}
        for position, (session, _) in list(self._session_configs.items()):
            if self.session_id(position) != session:
                # however it ended (closed here or elsewhere, or a fault), its config isn't the next one's
                self._session_configs.pop(position, None)
        self.changed.emit()

    def set_position(self, position: int) -> None:
        if position != self.position:
            self.position = position
            self.changed.emit()

    def set_recovering(self, recovering: bool) -> None:
        if recovering != self.recovering:
            self.recovering = recovering
            self.changed.emit()

