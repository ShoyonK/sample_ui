"""SetupViewModel: the configuration form (H-CFG-1..6). Fields show the draft as typed and their problem below
them; the rails table comes from the DUT config; profiles save and load the whole draft."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from bench_kit.qt.shims import pyqtProperty
from bench_kit.qt.viewmodel import BaseViewModel, DictListModel, qprop
from debug_harness.domains.setup.service import ConfigService
from debug_harness.state.station import StationState
from debug_harness.models.config import DCDC_MODES, DUT_KINDS, HFXO_MODES, POSITIONS, RF_PORTS

RAIL_ROLES = ["name", "channel", "maxVoltage", "voltage", "current", "enabled", "voltageError", "currentError"]
CHOICES = {"position": [str(p) for p in POSITIONS], "dut_kind": list(DUT_KINDS), "hw.rf_port": list(RF_PORTS),
           "hw.hfxo_mode": list(HFXO_MODES), "hw.dcdc_mode": list(DCDC_MODES)}


class SetupViewModel(BaseViewModel):
    changed = pyqtSignal()

    def __init__(self, config: ConfigService, state: StationState, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._rails = DictListModel(RAIL_ROLES, self)
        self._values: Dict[str, Any] = {}
        self._errors: Dict[str, str] = {}
        self._problem_count = 0
        self._dut_config_source = ""
        self._profile_names: List[str] = []
        self._profile_error = ""
        self._profile_mode = ""        # the profile dialog: "save", "load" or "" (closed)
        self._position_locked = ""
        # A refused change (Position while a session is open) leaves the draft as it was, so nothing differs:
        # the config's changed signal still reaches QML, which puts the control back to the draft's value.
        config.changed.connect(lambda: self._refresh(always=True))
        state.changed.connect(self._refresh)
        self._refresh()

    values = qprop("QVariantMap", "_values", changed)
    errors = qprop("QVariantMap", "_errors", changed)
    problemCount = qprop(int, "_problem_count", changed)
    dutConfigSource = qprop(str, "_dut_config_source", changed)
    profileNames = qprop("QStringList", "_profile_names", changed)
    profileError = qprop(str, "_profile_error", changed)
    profileMode = qprop(str, "_profile_mode", changed)
    positionLocked = qprop(str, "_position_locked", changed)   # why Position can't change now, or ""

    @pyqtProperty(QObject, constant=True)
    def rails(self) -> QObject:
        return self._rails

    @pyqtProperty("QVariantMap", constant=True)
    def choices(self) -> Dict[str, List[str]]:
        return {k: list(v) for k, v in CHOICES.items()}

    def _refresh(self, always: bool = False) -> None:
        draft = self._config.draft
        errors = dict(self._config.result.errors)
        values = {k: (str(v) if k == "position" else v) for k, v in draft.items() if k != "rails"}
        self._rails.set_items([{
            "name": r["name"], "channel": r["supply_channel"], "maxVoltage": f"{r['max_voltage_v']:g} V",
            "voltage": str(r["voltage_v"]), "current": str(r["current_limit_a"]), "enabled": bool(r["enabled"]),
            "voltageError": errors.get(f"rails.{i}.voltage_v", ""),
            "currentError": errors.get(f"rails.{i}.current_limit_a", ""),
        } for i, r in enumerate(draft["rails"])])
        layout = self._config.layout
        update = self._update_always if always else self._update
        update(values=values, errors=errors, problem_count=len(errors), position_locked=self._config.position_locked,
               dut_config_source=layout.dut_config if layout else "")

    @pyqtSlot(str, str)
    def setText(self, key: str, text: str) -> None:  # noqa: N802
        self._config.set_field(key, text)

    @pyqtSlot(str, bool)
    def setFlag(self, key: str, value: bool) -> None:  # noqa: N802
        self._config.set_field(key, value)

    @pyqtSlot(str, str)
    def setChoice(self, key: str, value: str) -> None:  # noqa: N802
        if value not in CHOICES.get(key, []):
            return
        self._config.set_field(key, int(value) if key == "position" else value)

    @pyqtSlot(int, str)
    def setRailVoltage(self, index: int, text: str) -> None:  # noqa: N802
        self._config.set_rail(index, "voltage_v", text)

    @pyqtSlot(int, str)
    def setRailCurrent(self, index: int, text: str) -> None:  # noqa: N802
        self._config.set_rail(index, "current_limit_a", text)

    @pyqtSlot(int, bool)
    def setRailEnabled(self, index: int, enabled: bool) -> None:  # noqa: N802
        self._config.set_rail(index, "enabled", enabled)

    @pyqtSlot(str)
    def openProfiles(self, mode: str) -> None:  # noqa: N802
        """Opens the profile dialog to save the draft under a name, or to load one."""
        if mode in ("save", "load"):
            self._update(profile_mode=mode, profile_names=self._config.profile_names(), profile_error="")

    @pyqtSlot()
    def closeProfiles(self) -> None:  # noqa: N802
        self._update(profile_mode="", profile_error="")

    @pyqtSlot(str)
    def saveProfile(self, name: str) -> None:  # noqa: N802
        problem = self._config.save_profile(name)
        self._update(profile_error=problem, profile_mode=self._profile_mode if problem else "")

    @pyqtSlot(str)
    def loadProfile(self, name: str) -> None:  # noqa: N802
        problem = self._config.load_profile(name) if name else "Choose a profile"
        self._update(profile_error=problem, profile_mode=self._profile_mode if problem else "")
