"""ConfigService: the configuration draft the Setup page edits (H-CFG-1..6).

The draft keeps values as typed; every change is checked at once (core/config_form.parse) and saved as the
draft file, valid or not, so nothing typed is lost. The rails come from the station's DUT config for the chosen
position and DUT kind: changing either fetches the layout again and keeps the values typed for rails of the
same name. Until the layout for the current choice has arrived, the draft has no config, so nothing can start
with rails from another DUT. Only a valid draft gives a config, and only a config can start anything.

The draft file is written SAVE_DELAY_MS after the last change (not on every keystroke), and at once by flush(),
which the container calls on shutdown.

Drafts read from files are checked first (config_form.read_draft). The working position can't change while it
has a session or an activity: the window would lose track of them.
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional

from bench_kit.observable import Event
from bench_kit.scheduler import Scheduler
from debug_harness.core.config_form import FormResult, default_draft, parse, rails_for, read_draft
from debug_harness.gateway.port import SessionPort
from debug_harness.models.config import POSITIONS, DutLayout, HarnessConfig
from debug_harness.models.station import IDLE
from debug_harness.state.station import StationState
from debug_harness.state.status import StatusLine
from debug_harness.stores.files import HarnessFiles, StoreError
from station_client.timers import Handle
from station_protocol.errors import ApiError

LAYOUT_KEYS = ("position", "dut_kind", "dut_config")
RAIL_KEYS = ("voltage_v", "current_limit_a", "enabled")
LOADING = "Loading the DUT config…"
SAVE_DELAY_MS = 500


class ConfigService:
    def __init__(self, port: SessionPort, files: HarnessFiles, state: StationState, status: StatusLine,
                 scheduler: Scheduler) -> None:
        self.changed = Event()
        self.instance_loaded = Event()       # (name): a profile was loaded with this last instance (H-CFG-4)
        self._scheduler = scheduler
        self._pending_save: Optional[Handle] = None
        self._port = port
        self._files = files
        self._state = state
        self._status = status
        self.layout: Optional[DutLayout] = None
        self.layout_error = ""
        self.layout_pending = False
        self._draft: Dict[str, Any] = default_draft()
        try:
            raw = files.load_draft()
            saved, problem = read_draft({} if raw is None else raw)   # a draft that's [] or "" is set aside too
        except StoreError as exc:
            saved, problem = None, str(exc)
        if saved is not None:
            self._draft = saved
        else:
            status.set(f"The saved configuration was set aside: {problem}")
        self.last_instance = files.load_last_instance()    # the instance looked at last (H-CFG-6)
        self.result: FormResult = self._check()
        state.set_position(self._draft["position"])

    @property
    def draft(self) -> Dict[str, Any]:
        return copy.deepcopy(self._draft)

    @property
    def config(self) -> Optional[HarnessConfig]:
        return self.result.config

    def start(self) -> None:
        self._fetch_layout()

    @property
    def position_locked(self) -> str:
        """Why the position can't change now, or "" when it can."""
        facts = self._state.facts
        if self._state.recovering:
            return f"Wait until position {self._state.position} has recovered"
        if facts is not None and facts.session is not None:
            return f"Close the session on position {facts.position} first"
        if facts is not None and facts.activity != IDLE:
            return f"Wait until the activity on position {facts.position} ends"
        return ""

    def set_field(self, key: str, value: Any) -> None:
        if key not in self._draft or key == "rails":
            raise KeyError(key)
        if self._draft[key] == value:
            return
        if key == "position" and (isinstance(value, bool) or value not in POSITIONS):
            raise ValueError(f"no position {value!r}")
        if key == "position" and self.position_locked:
            self._status.set(self.position_locked)
            self.changed.emit()       # the position control goes back to the position in use
            return
        self._draft[key] = value
        if key == "position":
            self._state.set_position(int(value))
        self._changed()
        if key in LAYOUT_KEYS:
            self._fetch_layout()

    def set_rail(self, index: int, key: str, value: Any) -> None:
        if key not in RAIL_KEYS:
            raise KeyError(key)
        rails: List[Dict[str, Any]] = self._draft["rails"]
        if not 0 <= index < len(rails) or rails[index][key] == value:
            return
        rails[index][key] = value
        self._changed()

    # ---- profiles ------------------------------------------------------------------------------------------

    def profile_names(self) -> List[str]:
        return self._files.profile_names()

    def save_profile(self, name: str) -> str:
        """Saves the draft under this name; returns a problem to show, or ""."""
        name = name.strip()
        try:
            self._files.save_profile(name, self._draft, self.last_instance)
        except (StoreError, OSError) as exc:
            return str(exc)
        self._status.set(f"Profile {name} saved")
        return ""

    def load_profile(self, name: str) -> str:
        try:
            raw, instance = self._files.load_profile(name)
            draft, problem = read_draft(raw)
        except StoreError as exc:
            return str(exc)
        if draft is None:
            return f"Profile {name} can't be used: {problem}"
        if draft["position"] != self._draft["position"] and self.position_locked:
            return f"Profile {name} is for position {draft['position']}: {self.position_locked.lower()}"
        self._draft = draft
        self._state.set_position(self._draft["position"])
        self._changed()
        self._fetch_layout()
        self._status.set(f"Profile {name} loaded")
        if instance:
            self.remember_instance(instance)
            self.instance_loaded.emit(instance)
        return ""

    def remember_instance(self, name: str) -> None:
        """The instance the user looked at last, saved with the draft (and into profiles saved from now)."""
        if name != self.last_instance:
            self.last_instance = name
            self._schedule_save()

    # ---- plumbing ------------------------------------------------------------------------------------------

    def _fetch_layout(self) -> None:
        asked = tuple(self._draft[k] for k in LAYOUT_KEYS)
        self.layout_pending = True
        self._changed()

        def got(layout: DutLayout) -> None:
            if asked != tuple(self._draft[k] for k in LAYOUT_KEYS):
                return    # the user changed it again meanwhile: a newer fetch is on its way
            self.layout, self.layout_error, self.layout_pending = layout, "", False
            self._draft["rails"] = rails_for(layout, self._draft["rails"])
            self._changed()

        def failed(error: ApiError) -> None:
            if asked != tuple(self._draft[k] for k in LAYOUT_KEYS):
                return
            self.layout, self.layout_error, self.layout_pending = None, error.message, False
            self._changed()

        self._port.dut_layout(*asked).then(got, failed)

    def _check(self) -> FormResult:
        result = parse(self._draft)
        layout_problem = self.layout_error or (LOADING if self.layout_pending or self.layout is None else "")
        if layout_problem:
            return FormResult(None, {**result.errors, "dut_config": layout_problem})
        return result

    def _changed(self) -> None:
        self.result = self._check()
        self._schedule_save()
        self.changed.emit()

    def _schedule_save(self) -> None:
        if self._pending_save is not None:
            self._pending_save.cancel()
        self._pending_save = self._scheduler.later(SAVE_DELAY_MS, self.flush)

    def flush(self) -> None:
        """Writes the draft file now if a change is waiting to be saved."""
        if self._pending_save is None:
            return
        self._pending_save.cancel()
        self._pending_save = None
        try:
            self._files.save_draft(self._draft, self.last_instance)
        except OSError as exc:
            self._status.set(f"Couldn't save the configuration draft: {exc}")
