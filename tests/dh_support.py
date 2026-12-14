"""Debug Harness test support: the real container on the in-memory fake, with a ManualScheduler (no sleeps).

Lives beside support.py (SiBench's); the harness tests sit in tests/debug_harness and use the `dh` fixture.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from bench_kit.scheduler import ManualScheduler
from debug_harness.app.container import ServiceContainer
from debug_harness.gateway.fake import FakeHarnessGateway
from debug_harness.gateway.fake.station import SETUP_MS, STEP_MS, SETUP_STEPS

SWEEP = "T.RxLpwAgcSweepTest.01.LPW.0001.0000.0000.0000"
PMON = "T.GpPmonTest.01.LPW.0001.0000.0000.0000"
SESSION_OPEN_MS = (len(SETUP_STEPS) + 1) * SETUP_MS
RUN_MS = 20 * STEP_MS     # long enough for any run in these tests to finish, cleanup included


class DebugHarness:
    """The harness as the app builds it, driven through its ViewModels."""

    def __init__(self, home: Path, start: bool = True, fake: Optional[FakeHarnessGateway] = None) -> None:
        self.home = home
        self.scheduler = ManualScheduler()
        self.fake = fake or FakeHarnessGateway(self.scheduler, clock=self._clock)
        self.launched: List[int] = []        # positions Open in SiBench started SiBench on
        self.container = ServiceContainer(self.fake, home, self.scheduler, launch=self._launch)
        self.shell = self.container.shell
        self.setup = self.shell.setup
        self.tests = self.shell.tests
        self.sequences = self.shell.sequences
        self.diagnostics = self.shell.diagnostics
        self.settings = self.shell.settings
        self.run = self.shell.run
        self.console = self.shell.console
        if start:
            self.container.start()
            self.advance(0)

    def _launch(self, position: int) -> int:
        self.launched.append(position)
        return 4242

    def _clock(self) -> float:
        return 1_700_000_000 + self.scheduler.now_ms / 1000.0

    def advance(self, ms: int) -> None:
        self.scheduler.advance(ms)

    def configure(self) -> None:
        """The smallest valid configuration: the defaults plus an output folder."""
        self.setup.setText("output_dir", r"C:\temp\results")

    def open_session(self) -> None:
        self.configure()
        self.shell.openSession()
        self.advance(SESSION_OPEN_MS)

    def choose(self, name: str) -> None:
        """Makes an instance current, as clicking its row does (a closed folder above it doesn't matter)."""
        self.tests.toggle(name)
        self.advance(0)
