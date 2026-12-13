# SiBench frontend

PyQt5 + QML frontend for SiBench, built with strict MVVM. Until the Station API service exists, it runs
against an in-memory fake that follows the same contract (requires rules, error codes, events).

This repository also holds a second station GUI, the **Debug Harness** (`src/debug_harness`, run with
`uv run debug-harness`): set up a station and DUT, edit test instances, and run them at one condition. Its
requirements and architecture are in [docs/debug_harness/](docs/debug_harness/), and the station methods it uses
in [docs/HARNESS_API.md](docs/HARNESS_API.md). Both GUIs share `src/bench_kit`: plumbing (`Call`, schedulers, the
ViewModel base), the theme and the base QML components.

- Architecture and class diagrams, generated from the code: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- The Station API contract: [docs/STATION_API.md](docs/STATION_API.md); for the backend: [docs/BACKEND_GUIDE.md](docs/BACKEND_GUIDE.md)
- The original plan, written before the code: [docs/FRONTEND_PLAN.md](docs/FRONTEND_PLAN.md)
- Screenshots of the real app: [docs/screenshots](docs/screenshots)
- What can go wrong and how we'll test it: [docs/CHAOS_TESTING.md](docs/CHAOS_TESTING.md)

## Run

Needs [uv](https://docs.astral.sh/uv/). It installs Python 3.10.5 and the dependencies itself.

```bash
uv sync
uv run sibench
```

Options:

| Flag | Meaning |
|---|---|
| `--backend fake` | the in-process fake station (default) |
| `--backend fake-tcp` | the fake behind a TCP server: the whole app runs over the wire (JSON-RPC) |
| `--backend api --host H --port P` | a real station service (port 47800 by default) |
| `--backend replay --trace FILE` | a station that answers from a recorded trace; `--replay-speed 0.25` slows it, `0` is as fast as possible |
| `--record-trace FILE` | record the whole wire to FILE, uncapped (fake-tcp, api, replay) |
| `--no-trace` | `--backend api`: don't keep the flight recorder |
| `--log-level DEBUG` | session log detail (default `INFO`) |
| `--scenario happy` | connected DUT, normal latency (default) |
| `--scenario flaky_dut` | the DUT drops after a few reads (try the recovery dialog) |
| `--scenario slow_rpc` | every call is about 10x slower (see busy states) |
| `--scenario disconnected_at_start` | start disconnected and use the Connect sheet |
| `--home PATH` | where settings live. The fake backend defaults to `~/.sibench/demo_home` so it never touches real SiBench settings |
| `--no-demo-data` | don't seed demo favorites, actions and sequences |

The `--scenario` flags apply to `fake` and `fake-tcp`.

Session logs go to `C:/temp/sibench/session_log_<timestamp>.log`.

### Station traces

Against a station (`--backend api`) SiBench keeps a flight recorder of the wire: every request, reply and event,
and what the user did, in `~/.sibench/traces/trace_<time>_<pid>.jsonl` (frames and file size capped, kept 30
days). To read one:

```bash
uv run sibench-trace trace.jsonl                    # the timeline, then per-method latencies
uv run sibench-trace trace.jsonl --stats            # only the latencies and the problems
uv run sibench-trace trace.jsonl --scrub out.jsonl  # a copy to share, host and user names removed
```

`--backend replay --trace FILE` plays a trace back to the real window, with no station or boards.

### From a script

`station_client.sync.SyncClient` talks to a station with blocking calls, for scripts and notebooks:

```python
from station_client.sync import SyncClient

with SyncClient("127.0.0.1", 47800, client="my-tool", trace_dir="~/.sibench/traces") as station:
    value = station.call("registers.read", pos=1, name="BUFC.LPMODE")
```

Settings files use the original SiRAT formats, all in `~/.sibench/` (`favorites.json`, `watch_list.json`,
`data_logger.json`, `sequences.json` …); see `src/sibench_ui/stores/formats.py`. This tool used to be called
SiRAT: on the first launch against a station, what SiRAT saved (`~/.sirat_*.json`, `~/.sirat/`) is copied
into `~/.sibench/` once and left in place (`src/sibench_ui/stores/legacy_import.py`).

From Python (for example a PyCharm debug console): `from sibench_ui.app.launch import launch_viewer; launch_viewer()`.

## Test

```bash
uv run pytest
```

| Folder | What it checks |
|---|---|
| `tests/unit/core` | bit math (property tests), parsing, search rules, formulas, requires table, actions, codegen |
| `tests/unit/gateway` | the fake behaves like the API contract |
| `tests/unit/domains` | user behaviour through ViewModels: read, write, confirm, verify, favorites, watch, sequences … |
| `tests/unit/station_protocol`, `tests/unit/station_client` | the shared packages on their own: framing, validation, the link, SyncClient, traces |
| `tests/contract` | Station API conformance over TCP; `SIBENCH_STATION=host:port` runs it against another station |
| `tests/integration` | cross-tab behaviour with the real container: connect, disconnect recovery, persistence across restarts; chaos; the replay station |
| `tests/e2e` | real QML window driven by mouse and keyboard through page objects; any QML warning fails the test |
| `tests/unit/test_architecture.py` | layering rules, file size, and the `.ui.qml` rules for Design Studio |
| `tests/debug_harness` | the Debug Harness: its own unit, ViewModel, window and architecture tests ([docs/debug_harness/ARCHITECTURE.md](docs/debug_harness/ARCHITECTURE.md)) |

The seeded chaos runner is left out unless you pass `-m chaos` ([docs/CHAOS_TESTING.md](docs/CHAOS_TESTING.md)).

Tests of the app use a `ManualScheduler` and never sleep; the wire tests run over real TCP sockets. Tests reference `@pytest.mark.req("5.write")` IDs, which point at
sections of `sirat_requirements.txt`.

## Build the executable

```bash
uv run python build_exe.py
```

This produces `dist/SiBench.exe`, a single file that needs no Python or Qt installed. The bundle carries only the Qt
the app uses, so a new QML import has to be added to `KEEP` in `packaging/sibench.spec`.

## Layout

```
src/station_protocol/  the Station API as code, shared by every tool and the station service (imports no app)
src/station_client/    a client any tool can use: connection, reconnect, heartbeat, SyncClient for scripts, the
                       wire trace and sibench-trace (depends only on the protocol)
src/bench_kit/         shared by both GUIs: Call, schedulers, Event, zoom, the ViewModel base, and the
                       BenchKit.Theme / BenchKit.Components QML modules (imports no application)
src/debug_harness/     the Debug Harness (docs/debug_harness/ARCHITECTURE.md)
src/sibench_ui/
  app/          bootstrap: Application, ServiceContainer (composition root), launch, Qt scheduler
  models/       shared dataclasses (stdlib only)
  state/        StationState, SelectionState, PreferencesState, StatusLine
  core/         pure Python: bits, formatting, search, requires, formulas, ops, actions, codegen
  gateway/      station interfaces (port.py), Call, errors, ActivityTracker
    wire/       the app's side of station_protocol: method bindings, codec into models/, events
    api/        ApiStationGateway: the real client, on a station_client Link
    fake/       in-memory station and FakeStationServer (the fake over TCP)
  shared/       ViewModel base + list model, InteractionService, DialogsViewModel, ErrorPresenter
  stores/       JSON persistence (the original SiRAT formats, in ~/.sibench) + demo data
  domains/      one folder per feature: services + ViewModels
    shell/ connection/ registers/ annotations/ history/ monitoring/ automation/ dumps/
    radio/ instruments/ advanced/ station_tests/ sessions/ settings/ logs/
  qml/
    SiBench/Widgets/  SiBench's own widgets and tokens (SiTheme); the shared theme and components are in bench_kit
    shell/      window chrome: top bar, nav rail, page host, bottom dock, status bar, pop-outs
    pages/      registers/ watch/ actions/ sequences/ dumps/ radio/ dutcontrol/ instruments/ advanced/
                tests/ settings/ dock/
    dialogs/    confirm, alert, prompt, disconnect recovery, connect sheet, progress, toasts
```

### Design Studio

Open `designstudio/SiBench.qmlproject` (the Debug Harness has `designstudio/DebugHarness.qmlproject`). Each screen is split into two files:

- `XxxForm.ui.qml`: layout only. Edit these in Design Studio.
- `Xxx.qml`: binds the form to its ViewModel. Edit these in code.

The forms contain no logic and no ViewModel references; `tests/unit/test_architecture.py` enforces this.

## Type checking

The package type-checks with [pyrefly](https://pyrefly.org) (config in `pyproject.toml`):

```bash
uv run pyrefly check
```

`tests/unit/test_typing.py` runs it with the test suite, so a type error fails the tests. Qt names that PyQt5's
stubs miss or mistype come from `bench_kit.qt.shims`.

## Validating what comes from disk

Settings files, sessions and settings exports are validated with pydantic when they're loaded
(`src/sibench_ui/stores/schemas/`). Invalid entries are skipped, not fatal: each one is written to the Log panel,
a toast says how many were skipped, and the original file is copied to `<file>.bak` before anything can
overwrite it. An action with any invalid operation is skipped as a whole, so half an action never runs.
Inside the app, plain dataclasses are used and pyrefly checks them.
