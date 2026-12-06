"""Harness: a wired app without a window (real container, fake station, scripted dialogs)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, List, Optional

from sibench_ui.app.container import ServiceContainer
from sibench_ui.gateway.fake import FakeStationGateway
from sibench_ui.gateway.scheduler import ManualScheduler
from sibench_ui.models.registers import ChipInfo
from sibench_ui.shared.interactions import ScriptedInteractions
from sibench_ui.stores.demo_data import seed_demo_data
from sibench_ui.stores.json_store import UserStores


class Harness:
    """A wired app without a window: the real container, fake station, scripted dialogs."""

    def __init__(self, home: Path, seed: bool = True, connect: bool = True, real_dialogs: bool = False,
                 chip: Optional[ChipInfo] = None) -> None:
        self.home = home
        self._options = {"connect": connect, "real_dialogs": real_dialogs, "chip": chip}
        self._closed = False
        self._reopened: Optional["Harness"] = None   # what restart() opened; close() closes it too
        if seed:
            seed_demo_data(UserStores.in_home(home))
        self.scheduler = ManualScheduler()
        self.fake = FakeStationGateway(self.scheduler)
        if chip is not None:  # e.g. an Everest chip for WiFi PHYs
            self.fake.set_chip(chip)
        self.ix = ScriptedInteractions()
        # real_dialogs: E2E tests answer the actual QML dialogs; other tests script the answers
        self.container = ServiceContainer(self.fake, home, self.scheduler, "test", None if real_dialogs else self.ix)
        self.shell = self.container.shell
        self.state = self.container.state
        self.prefs = self.container.prefs
        self.selection = self.container.selection
        self.services = self.container.services
        self.container.start(autoconnect=connect)

    def register(self, name: str):
        reg = self.services.catalog.register(name)
        assert reg is not None, f"unknown register {name}"
        return reg

    def select(self, name: str, by_user: bool = True):
        reg = self.register(name)
        self.selection.select(reg, by_user=by_user)
        return reg

    def connect_also(self, position: int) -> "Harness":
        """Connects another DUT position on the station; the GUI's selected position stays."""
        self.fake.connect_dut(position)
        self.scheduler.run_pending()
        return self

    def take_dump(self, peripherals: List[str], name: str = "before", description: str = "") -> None:
        """Takes a dump of `peripherals` through the picker, naming it in the prompt."""
        picker = self.shell.dumpPicker
        self.shell.dumps.openPicker()
        picker.selectNone()
        names = [r["name"] for r in picker.peripherals.items]
        for p in peripherals:
            picker.togglePeripheral(names.index(p))
        self.ix.answer_next({"name": name, "description": description})
        picker.startPicked()
        self.scheduler.run_pending()

    def close(self) -> None:
        """What closing the app does (ServiceContainer.stop: the last auto-save, stopping the chamber poll), so
        nothing of this app is left running. Safe to call twice; the fixtures call it after each test."""
        if not self._closed:
            self._closed = True
            self.container.stop()
        if self._reopened is not None:
            self._reopened.close()

    def restart(self, **changes: Any) -> "Harness":
        """Closes the app and opens it again on the same home folder, with the same options unless `changes`
        names one (connect, real_dialogs, chip): restart(connect=False) reopens it without connecting."""
        unknown = set(changes) - set(self._options)
        assert not unknown, f"Harness has no option {sorted(unknown)}"
        self.close()
        self._reopened = Harness(self.home, seed=False, **{**self._options, **changes})
        return self._reopened
