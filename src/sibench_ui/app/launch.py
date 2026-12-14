"""Entry points: `sibench` / `python -m sibench_ui` (standalone) and launch_viewer() (req §1, from a test context)."""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import math
import sys
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from station_client.trace import TraceRecorder
from sibench_ui import __version__
from sibench_ui.app import crash_guard
from sibench_ui.app.application import Application, ensure_qt_app
from sibench_ui.app.container import ServiceContainer
from sibench_ui.app.logging_setup import setup_logging
from sibench_ui.app.paths import daily_log_dir, default_home, dumps_dir, session_log_dir, traces_dir
from bench_kit.qt.post import QtPoster
from bench_kit.qt.scheduler import QtScheduler
from sibench_ui.gateway.api.client import ApiStationGateway
from sibench_ui.gateway.fake.chip import build_chip
from sibench_ui.gateway.fake.fake_station import FakeStationGateway
from sibench_ui.gateway.fake.scenarios import SCENARIOS, Scenario, apply_scenario
from sibench_ui.gateway.fake.server import serve
from station_protocol.framing import DEFAULT_PORT
from sibench_ui.gateway.port import CLIENT, PROTOCOL, StationGateway
from sibench_ui.gateway.replay import ReplayStationServer
from sibench_ui.gateway.replay.server import MIN_SPEED
from sibench_ui.stores.demo_data import seed_demo_data, seed_demo_dumps
from sibench_ui.stores.legacy_import import import_legacy_data
from sibench_ui.stores.json_store import UserStores

_running: Optional[Application] = None


BACKENDS = ("fake", "fake-tcp", "api", "replay")


def build_app(backend: str = "fake", scenario: str = "happy", home: Optional[Path] = None,
              seed_demo: bool = True, argv: Optional[List[str]] = None, dumps: Optional[Path] = None,
              host: str = "127.0.0.1", port: int = DEFAULT_PORT, record_trace: Optional[Path] = None,
              flight_recorder: Optional[Path] = None, replay_trace: Optional[Path] = None,
              replay_speed: float = 1.0, replay_strict: bool = False) -> Tuple[Application, Scenario]:
    """Builds the application on one of four backends (docs/JSONRPC_MIGRATION.md section 5):

    - fake: the fake station in this process, with a scenario applied;
    - fake-tcp: the fake station behind a TCP server in this process, reached over JSON-RPC like a real one;
    - api: the station service at host:port;
    - replay: a station in this process that answers from `replay_trace` (gateway/replay/server.py), at
      `replay_speed` (1 real time, 0 as fast as it can); `replay_strict` refuses any request it has no reply for.

    The wire can be recorded on the TCP backends (station_client/trace.py): everything, to `record_trace`, or
    as a flight recorder (frames and file size capped, old traces deleted) into the `flight_recorder` folder.
    What the user does is recorded with it.

    Demo data is only seeded for the fake backends, so a real station's home folder is never touched; there, on the
    first launch, what the old tool (SiRAT) saved is copied into ~/.sibench instead. The fake backends keep their
    dumps in the demo home too (with three demo dumps to compare), not in the real dumps folder.
    """
    if backend not in BACKENDS:
        raise SystemExit(f"Unknown backend {backend!r}. Choose one of: {', '.join(BACKENDS)}")
    if backend == "replay" and replay_trace is None:
        raise SystemExit("The replay backend needs a trace to play: --trace <file>")
    if backend == "fake" and record_trace is not None:
        raise SystemExit("The fake backend has no wire to record; use --backend fake-tcp")
    home = home or default_home(backend)
    imported = import_legacy_data(home) if backend == "api" else []
    if dumps is None:
        dumps = dumps_dir() if backend == "api" else home / ".sibench" / "dumps"
    if seed_demo and backend != "api":
        seed_demo_data(UserStores.in_home(home))
        seed_demo_dumps(dumps, build_chip(), dt.date.today())
    qt_app, created = ensure_qt_app(argv)
    scheduler = QtScheduler()
    gateway: StationGateway
    on_shutdown: List[Callable[[], None]] = []
    recorder: Optional[TraceRecorder] = None
    replay_warnings: List[str] = []
    if backend == "fake":
        fake = FakeStationGateway(scheduler)
        chosen = apply_scenario(fake, scenario)
        gateway, label = fake, f"Fake backend · scenario {scenario}"
    else:
        if backend == "fake-tcp":
            server, chosen = serve(port=0, scenario=scenario)
            on_shutdown.append(server.stop)   # its socket and threads go with the app
            host, port = server.address
            label = f"Fake backend over TCP ({host}:{port}) · scenario {scenario}"
        elif backend == "replay":   # what the user does on screen asks for the replies; nothing connects by itself
            assert replay_trace is not None
            try:
                replay = ReplayStationServer(replay_trace, speed=replay_speed, strict=replay_strict)
            except (OSError, ValueError) as exc:
                raise SystemExit(f"Can't replay {replay_trace}: {exc}") from None
            replay.start()
            replay_warnings = replay.warnings
            on_shutdown.append(replay.stop)
            host, port = replay.address
            chosen = Scenario("replay", f"A replay of {replay_trace.name}", autoconnect=False)
            label = f"Replay of {replay_trace.name} · {replay_speed:g}x"
        else:   # a real station: nothing connects to a DUT until the user asks
            chosen = Scenario("station", "A station service", autoconnect=False)
            label = f"Station at {host}:{port}"
        recorder = _recorder(backend, host, port, record_trace, flight_recorder)
        gateway = _api_gateway(host, port, scheduler, recorder)
    container = ServiceContainer(gateway, home, scheduler, backend_label=label, dumps_dir=dumps,
                                 breadcrumb=recorder.record_ui if recorder is not None else None)
    if recorder is not None and not recorder.failed:
        container.services.log.info(f"Recording the station trace to {recorder.path}")
    for warning in replay_warnings:   # what of the trace can't be played
        container.services.log.warning(warning)
    if imported:
        container.services.log.info(f"Imported your SiRAT settings into {home / '.sibench'}: {', '.join(imported)}")
    return Application(qt_app, container, owns_qt_app=created, on_shutdown=on_shutdown), chosen


def _recorder(backend: str, host: str, port: int, record_trace: Optional[Path],
              flight_recorder: Optional[Path]) -> Optional[TraceRecorder]:
    """A lossless recorder for record_trace, else a flight recorder in that folder, else none."""
    header = {"client": CLIENT, "app_version": __version__, "protocol": PROTOCOL, "backend": backend,
              "host": host, "port": port}
    if record_trace is not None:
        return TraceRecorder(record_trace, **header)
    if flight_recorder is not None:
        return TraceRecorder.flight_recorder(flight_recorder, **header)
    return None


def _api_gateway(host: str, port: int, scheduler: QtScheduler,
                 recorder: Optional[TraceRecorder] = None) -> ApiStationGateway:
    """The JSON-RPC client, its callbacks posted to the GUI thread. It connects in the background: the app's
    first calls wait for the connection, and if the station can't be reached the app still opens and the client
    keeps retrying (the log says so). The recorder, if any, is closed with it."""
    poster = QtPoster()   # the gateway holds poster.post, which keeps it alive
    gateway = ApiStationGateway(host, port, scheduler, poster.post, tracer=recorder)
    gateway.start()
    return gateway


def _speed(text: str) -> float:
    """--replay-speed: 0, or a number from MIN_SPEED up."""
    try:
        speed = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {text!r}") from None
    if not math.isfinite(speed) or speed < 0 or 0 < speed < MIN_SPEED:
        raise argparse.ArgumentTypeError(f"must be 0 (as fast as possible) or at least {MIN_SPEED:g}")
    return speed


def _parse(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="sibench", description="SiBench register access tool")
    parser.add_argument("--backend", choices=BACKENDS, default="fake",
                        help="fake: in-process fake; fake-tcp: the fake over TCP (JSON-RPC); api: a station service; "
                             "replay: a station that answers from a recorded trace (--trace)")
    parser.add_argument("--scenario", choices=sorted(SCENARIOS), default="happy",
                        help="fake backend scenario (fake and fake-tcp)")
    parser.add_argument("--host", default="127.0.0.1", help="station service host (api)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="station service port (api)")
    parser.add_argument("--home", type=Path, default=None, help="folder holding user settings")
    parser.add_argument("--position", type=int, choices=range(1, 5), default=None, metavar="1-4",
                        help="connect this position's DUT at start (the Debug Harness opens SiBench this way)")
    parser.add_argument("--no-demo-data", action="store_true", help="don't seed demo favorites/actions")
    parser.add_argument("--record-trace", type=Path, default=None, metavar="FILE",
                        help="record the whole wire to FILE, with no limits (fake-tcp, api, replay); without it, "
                             f"--backend api keeps a capped flight recorder in {traces_dir()}")
    parser.add_argument("--trace", type=Path, default=None, metavar="FILE", help="the trace to play (replay)")
    parser.add_argument("--no-trace", action="store_true",
                        help="--backend api: don't keep the flight recorder (a soak run of days, say)")
    parser.add_argument("--replay-speed", type=_speed, default=1.0, metavar="X",
                        help=f"replay: 1 real time, 0.25 slow motion (down to {MIN_SPEED:g}), 0 as fast as possible")
    parser.add_argument("--log-level", default="INFO", type=str.upper,   # any other name was looked up in logging
                        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    """The `sibench` command: parse arguments, set up logging, build and run the app. Returns the exit code."""
    args = _parse(sys.argv[1:] if argv is None else argv)
    log_path = setup_logging(getattr(logging, str(args.log_level).upper(), logging.INFO),
                             session_log_dir(), daily_log_dir())
    flight = traces_dir() if args.backend == "api" and args.record_trace is None and not args.no_trace else None
    app, scenario = build_app(args.backend, args.scenario, args.home, not args.no_demo_data,
                              host=args.host, port=args.port, record_trace=args.record_trace,
                              flight_recorder=flight, replay_trace=args.trace, replay_speed=args.replay_speed)
    if log_path:
        logging.getLogger("SiBench").info("Session log: %s", log_path)
    crash_guard.install(app.container.services.log, app.container.interactions)
    window = app.load()
    window.showMaximized()  # req 1: initial state maximized
    app.container.start(autoconnect=scenario.autoconnect or args.position is not None,
                        position=args.position or app.container.state.position)
    return app.exec()


def _start_viewer(log_level: int, scenario: str) -> Application:
    global _running
    setup_logging(log_level, session_log_dir(), daily_log_dir())
    app, chosen = build_app("fake", scenario)
    # Remembered only once the window is up: an app whose QML failed to load was remembered before, and every
    # later launch_viewer() only "brought to front" its missing window, so SiBench could never open again.
    try:
        app.load()
    except BaseException:
        app.shutdown()
        raise
    _running = app
    app.add_shutdown_step(lambda: _forget(app))   # shut down (the host app quit): a later launch starts afresh
    # the DUT selected when SiBench last closed, as the standalone launch does (it connected DUT 1 before)
    app.container.start(autoconnect=chosen.autoconnect, position=app.container.state.position)
    return app


def _forget(app: Application) -> None:
    global _running
    if _running is app:
        _running = None


# `parent` is unused; it keeps the call signature the old SiRAT launcher uses (req 1).
def launch_viewer(parent: object = None, log_level: int = logging.INFO, scenario: str = "happy") -> int:
    """Blocking launch from Python/PyCharm. A second call brings the existing window to front."""
    global _running
    if _running is not None:
        _running.bring_to_front()
        return 0
    app = _start_viewer(log_level, scenario)
    try:
        return app.exec() if app.owns_qt_app else 0
    finally:
        if app.owns_qt_app:
            _running = None


def launch_viewer_async(parent: object = None, log_level: int = logging.INFO, scenario: str = "happy") -> Application:
    """Non-blocking: needs a Qt event loop already running in this thread (e.g. PyCharm's Qt integration)."""
    global _running
    if _running is not None:
        _running.bring_to_front()
        return _running
    return _start_viewer(log_level, scenario)
