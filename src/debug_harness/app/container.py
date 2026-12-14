"""ServiceContainer: the Debug Harness's composition root. Builds every service and ViewModel and wires them.

Nothing else constructs services; tests build a container with the fake gateway, a ManualScheduler and a tmp
home, exactly as the app does with a QtScheduler.
"""

from __future__ import annotations

from pathlib import Path

from bench_kit.scheduler import Scheduler
from debug_harness.domains.console.service import ConsoleLog
from debug_harness.domains.console.viewmodel import ConsoleViewModel
from debug_harness.domains.diagnostics.service import FIRMWARE_REFRESH, DiagnosticsService
from debug_harness.domains.diagnostics.viewmodel import DiagnosticsViewModel
from debug_harness.domains.run.service import RunService
from debug_harness.domains.run.viewmodel import RunViewModel
from debug_harness.domains.sequences.service import SequencesService
from debug_harness.domains.sequences.viewmodel import SequencesViewModel
from debug_harness.domains.settings.viewmodel import SettingsViewModel
from debug_harness.domains.setup.service import ConfigService
from debug_harness.domains.setup.viewmodel import SetupViewModel
from debug_harness.app.sibench import launch_sibench
from debug_harness.domains.shell.bench import BenchService, Launch
from debug_harness.domains.shell.connection import ConnectionService
from debug_harness.domains.shell.session import SessionService
from debug_harness.domains.shell.startup import StartupService
from debug_harness.domains.shell.viewmodels import ShellViewModel, StartupViewModel
from debug_harness.domains.tests.service import TestsService
from debug_harness.domains.tests.viewmodel import TestsViewModel
from debug_harness.gateway.activities import ActivityRouter
from debug_harness.gateway.port import HarnessGateway
from debug_harness.state.preferences import Preferences, PreferencesState
from debug_harness.state.station import StationState
from debug_harness.state.status import StatusLine
from debug_harness.stores.files import HarnessFiles


class ServiceContainer:
    def __init__(self, gateway: HarnessGateway, home: Path, scheduler: Scheduler,
                 launch: Launch = launch_sibench, backend: str = "demo") -> None:
        self.gateway = gateway
        self.scheduler = scheduler
        self.files = HarnessFiles(home)
        self.status = StatusLine()
        self.prefs = PreferencesState(Preferences.from_dict(self.files.load_preferences()), self._save_preferences)
        self.state = StationState()
        router = ActivityRouter(gateway)
        self.console_log = ConsoleLog(gateway)
        self.connection = ConnectionService(gateway, self.state, self.status, scheduler)
        self.config = ConfigService(gateway, self.files, self.state, self.status, scheduler)
        self.runs = RunService(gateway, router, self.status)
        self.sessions = SessionService(gateway, gateway, self.config, self.runs, self.state, self.status)
        self.tests = TestsService(gateway, gateway, self.config, self.runs, self.state, self.status,
                                  scheduler)
        self.sequences = SequencesService(self.files, self.tests, self.config, self.state, self.status)
        self.diagnostics = DiagnosticsService(gateway, self.runs, self.state, self.config, self.tests,
                                              self.sequences, self.status)
        self.startup = StartupService(self.config, self.sessions, self.state, self.status)
        self.bench = BenchService(gateway, self.state, self.config, self.console_log, self.status, launch)
        self.shell = ShellViewModel(self.state, self.prefs, self.status, self.config, self.sessions, self.bench, {
            "setup": SetupViewModel(self.config, self.state),
            "tests": TestsViewModel(self.tests, self.config, self.state),
            "sequences": SequencesViewModel(self.sequences, self.tests, self.config, self.state),
            "run": RunViewModel(self.runs, self.config, self.state, self.tests, self.sequences),
            "diagnostics": DiagnosticsViewModel(self.diagnostics, self.runs, self.state, self.status),
            "settings": SettingsViewModel(self.prefs, self.status, backend),
            "console": ConsoleViewModel(self.console_log),
            "startup": StartupViewModel(self.startup),
        }, unsaved=self.tests.unsaved_names)

        # what was fetched from the station is fetched again each time it answers hello: at start, and after it
        # was unreachable
        self.connection.connected.connect(self.config.start)
        self.connection.connected.connect(self.tests.load)
        self.startup.watch(self.connection)     # after config.start: the DUT config is being fetched again by then
        self.startup.needs_setup.connect(lambda: self.shell.navigate("setup"))
        self.runs.started.connect(self._show_activity)
        self.runs.proposed.connect(lambda: self.shell.navigate("run"))

    def _show_activity(self) -> None:
        """A started activity is followed on the Run page, except a firmware refresh: Diagnostics shows it."""
        current = self.runs.current
        if current is None or current.kind != FIRMWARE_REFRESH:
            self.shell.navigate("run")

    def start(self, ask_position: bool = False) -> None:
        """Connects to the station; ask_position: first asks which position to open a session on (H-RUN-14)."""
        if ask_position:
            self.startup.ask()
        self.connection.start()

    def stop(self) -> None:
        """Stops retrying the station and the Tests page's wait for an answer, and writes a draft change still
        waiting to be saved."""
        self.connection.stop()
        self.tests.stop()
        self.config.flush()

    def _save_preferences(self, prefs: Preferences) -> bool:
        try:
            self.files.save_preferences(prefs.to_dict())
        except OSError as exc:
            self.status.set(f"Couldn't save preferences: {exc}")
            return False
        return True
