"""Starts the Debug Harness. Today only on the in-memory fake station (--backend fake); the protocol 3 client
comes later."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import List, Optional, Tuple

from bench_kit.qt.scheduler import QtScheduler
from debug_harness.app.application import Application, ensure_qt_app
from debug_harness.app.container import ServiceContainer
from debug_harness.app.paths import default_home
from debug_harness.gateway.fake import FakeHarnessGateway

SCENARIOS = ("happy", "failing", "fault")


def build_app(scenario: str = "happy", home: Optional[Path] = None) -> Tuple[Application, FakeHarnessGateway]:
    qt_app, _ = ensure_qt_app()
    scheduler = QtScheduler()
    fake = FakeHarnessGateway(scheduler)
    apply_scenario(fake, scenario)
    container = ServiceContainer(fake, home or default_home(), scheduler)
    app = Application(qt_app, container)
    container.start(ask_position=True)
    return app, fake


def apply_scenario(fake: FakeHarnessGateway, scenario: str) -> None:
    """happy: everything passes; failing: the AGC sweep fails its limits; fault: position 1 starts faulted."""
    if scenario == "failing":
        fake.script_failure("T.RxLpwAgcSweepTest.01.LPW.0001.0000.0000.0000",
                            "AGC gain step 7 measured 2.9 dB, limit 3.0 ± 0.5 dB")
    elif scenario == "fault":
        fake.set_fault(1, "The DUT stopped responding (power switch tripped)")
    elif scenario != "happy":
        raise ValueError(f"Unknown scenario {scenario}; choose one of {', '.join(SCENARIOS)}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="debug-harness")
    parser.add_argument("--backend", choices=("fake",), default="fake", help="fake: the in-memory station")
    parser.add_argument("--scenario", choices=SCENARIOS, default="happy")
    parser.add_argument("--home", type=Path, help="where preferences, the draft and profiles live")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app, _ = build_app(args.scenario, args.home)
    app.load()
    return app.exec()
