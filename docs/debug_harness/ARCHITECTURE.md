# Debug Harness — architecture

How the Debug Harness's code is laid out and why. What it must do is in [REQUIREMENTS.md](REQUIREMENTS.md); the
station methods it calls are in [../HARNESS_API.md](../HARNESS_API.md). SiBench's architecture, generated from its
code, is in [../ARCHITECTURE.md](../ARCHITECTURE.md); the harness follows the same pattern.

**State (2026-12-14):** the shell and the Setup, Tests, Sequences, Diagnostics and Settings pages, on an in-memory
fake station. Not built yet: the protocol 3 client.

## Run and test

```bash
uv run debug-harness                      # or: python -m debug_harness
uv run debug-harness --scenario failing   # one instance fails its limits
uv run debug-harness --scenario fault     # position 1 starts with a fault (try Recover)
uv run pytest tests/debug_harness
```

The screens' forms open in Qt Design Studio through `designstudio/DebugHarness.qmlproject` (H-UI-7). Edit the
`*Form.ui.qml` files there; the `.qml` wrappers bind them to the ViewModels.

`--home PATH` chooses where the harness keeps its files (default `~/.debug_harness`: preferences, the configuration
draft with the last instance looked at, and named profiles under `profiles/`, which also remember it). `--backend fake` is the only backend until protocol 3 exists.

## Packages

```
src/bench_kit/       shared with SiBench: plumbing and the look (imports no application)
src/debug_harness/   this tool (never imports sibench_ui; sibench_ui never imports it)
src/test_sequence/   the test-sequence format, shared by every tool and the station (stdlib and lxml only)
src/station_protocol/, src/station_client/   the wire, shared by every station GUI (used once protocol 3 lands)
```

**`bench_kit`** holds what any bench GUI could use, one implementation of each (REQUIREMENTS.md H-ARCH-1, Q-23):

| Module | What |
|---|---|
| `call.py` | `Call`: the async result of one gateway request (`then`, `succeeded`, `failed`) |
| `scheduler.py` | `Scheduler`, and `ManualScheduler` so tests control time exactly, with no sleeps |
| `observable.py` | `Event`: services publish changes without depending on Qt |
| `zoom.py` | text size, 70 % to 150 % |
| `code_colors.py` | the colours code is shown in, light and dark |
| `qt/` | the only Qt in the kit: `QtScheduler`, `QtPoster`, the ViewModel base (`qprop`, `BaseViewModel`, `DictListModel`), the code editor's highlighters (`HighlighterHost`, `XmlHighlighter`), Ctrl+wheel zoom, typed shims for PyQt5's stubs |
| `qml/BenchKit/Theme` | the `Theme` singleton: colours, spacing, type, light and dark |
| `qml/BenchKit/Components` | base components: buttons, fields, cards, chips, status pill, dialogs, code editor, console panel, plots |

QML imports these by module (`import BenchKit.Theme 1.0`), never by path. A widget or token only one tool uses
stays in that tool: SiBench's own are in its `SiBench.Widgets` module.

**`test_sequence`** is the format of sequence and instance files, defined once (REQUIREMENTS.md section 5). No tool
has XML code of its own for these files (H-ARCH-5).

| Module | What |
|---|---|
| `schema/` | `TestSequenceLibrary.xsd` 1.2 and `env_preset.xsd`, copies of the framework's |
| `model.py` | frozen dataclasses, one per element; absent optional elements are `None`, so files keep their meaning |
| `sequence_xml.py` | read (refusing what the schema rejects) and write (valid, UTF-8, atomic) sequence files |
| `env_preset.py` | the `env-preset` table, read by the runner's own rules into typed conditions |
| `values.py`, `filters.py` | prop values by their .NET type name; `Include` / `Exclude`, applied as the runner does |
| `order.py` | the runner's four run orders across DUT positions |
| `instance_xml.py` | instance files (`Root/TESTS/TEST`): structure and typed props, each problem at its line |
| `check.py` | `check()`: every problem in a sequence, with its path, including its instance files and overrides |
| `expand.py` | `expand()`: the ordered steps, as the runner's `build_test_order` gives them |

Its tests are in `tests/sequence_library/`, with the framework's sample files in `samples/`.

`order.py` and `expand.py` are the station's: it expands and runs a sequence, and the harness only shows the plan
it returns (H-RUN-5). The harness doesn't call them; they are kept in the shared library for the station's work.

## Layers

As in SiBench (H-ARCH-2). Each layer imports only the ones below it; `tests/debug_harness/test_harness_architecture.py`
checks every rule here.

```
qml/          .ui.qml forms (layout only, for Design Studio) and .qml wrappers (bindings to ViewModels)
domains/*/viewmodel(s).py   ViewModels: Qt properties and slots, no station calls
domains/*/service.py        services: the behaviour, plain Python, talk to the station only through the port
gateway/port.py             the station as the harness sees it (HarnessGateway); gateway/fake/ implements it
state/, stores/, core/, models/   what the GUI knows, its files, pure logic, and dataclasses
app/          composition root: builds everything and wires it (container.py), the QML engine, the launcher
```

| Folder | Holds |
|---|---|
| `models/` | dataclasses for the configuration, the station's facts and events, instances, plans and results (standard library only) |
| `core/` | pure logic: the configuration form as data and its checks (`config_form.py`), the section 8 state label and what each action needs (`states.py`), the instance tree (`test_tree.py`), the Diagnostics snapshot, which is also the allowlist of what it may share (`diagnostics.py`), a sequence file's instance list as the Sequences page edits it, keeping the rest of the file (`sequence_doc.py`), an instance file's problems from the shared library (`instance_check.py`), which the Tests page checks as the user types and the fake station checks on read and save (H-XML-2) |
| `state/` | `StationState` (link, identity, every position's facts, the open session's config), `PreferencesState`, `StatusLine` |
| `stores/files.py` | the files in the home folder: atomic writes, schema version, profile names that can't be paths |
| `gateway/` | `port.py` (one interface per API area), `activities.py` (routes each activity's events to whoever started it), `fake/` (the harness API in memory, with a small workspace) |
| `domains/shell/` | connection to the station, the question at startup (`startup.py`: which position, then open a session there), the session (open, close, recover, wind-down on quit), Open in SiBench and Disconnect DUT (`bench.py`: SiBench is started by its command line, `app/sibench.py`, never imported), the window's state, and `ShellViewModel` (exposed to QML as `app`) |
| `domains/setup/` | the configuration draft and profiles (Setup page) |
| `domains/tests/` | the instance tree, the selected instance's XML and its edits, saving with the SHA-256 check, Run Test / Run once (Tests page) |
| `domains/sequences/` | the user's sequences (framework files in `~/.debug_harness/sequences`, through the shared library), the run order as edited, saved as it changes, and Run Sequence / Run once through the Tests service (Sequences page). The selected entry is the Tests page's current instance, so both pages share one XML editor state |
| `domains/diagnostics/` | the snapshot (taken when the page opens and on request, from what the GUI holds and `session.info`), its export and copy; the firmware, read when a session opens and after each activity, and its refresh (an activity that stays on this page); the modules the last run imported (Diagnostics page) |
| `domains/settings/` | the station's address, kept in the preferences and used when the harness starts; the window's theme and text size are the shell's, shown here too (Settings page) |
| `domains/run/` | the plan waiting for Start (the plan popup), then the activity in progress: set-up, steps, cleanup, abort, the outcome (the run bar above the console; each line also goes to the console) |
| `domains/console/` | the docked console's bounded lines |

## Rules worth knowing

- **The plan is shown before it runs.** Run Test, Run Sequence and Run once save the instance and resolve it; a popup
  over the page shows the plan (position, config files, condition, rails, what's simulated, the steps, any problems) and nothing
  touches hardware until Start (H-RUN-5). A plan whose instance was edited since, or a one-shot plan whose
  configuration changed since, can't be started: what runs is what was shown (H-RUN-6).
- **The station decides what runs.** A run sends a sequence (`core/sequence_doc.py`: `for_run` for a sequence
  file, `single` for one instance) with the configuration's condition, and the station expands it into the plan's
  steps. The Sequences page shows which entries the file selects as a guide; the plan is what runs.
- **Sessions are known by their id.** The station gives each session an id; a session's configuration is kept
  under it (`StationState`), and a plan is tied to it, so one that ended and reopened isn't taken for the old one.

- **One activity at a time.** `RunService` refuses to start a second hardware activity while one is going
  (H-RUN-8); the station refuses it too. Abort is queued until the activity's id arrives.
- **No coercion.** A field holds what the user typed; `core/config_form.py` reports what's wrong with it and
  never quietly turns it into something else (H-CFG-3).
- **Edits survive.** Edits to an instance's XML are kept per instance while browsing, saved before a run, and saved
  only if the file on disk is still the one loaded (H-XML-4); otherwise the user chooses Reload or Overwrite.
- **Quitting with a session open** closes the session first (H-RUN-13).
- **The window never changes page by itself.** What runs is followed in the run bar above the console; the station
  logs set-up and the tests' output to the console, and `RunService`'s `report` adds each step's result and the
  outcome; the plan to start is a
  popup over the page the run was asked from.
- **Asked at startup.** The app (not the test container, which starts without it) asks which position to work on;
  Connect opens a session there once the station has answered and the DUT config has arrived, through the same
  rules as Open session (H-RUN-14).
- **No retries** of hardware actions, by the GUI or the fake (H-RUN-12). Only the connection to the station
  retries.

## Tests

`tests/debug_harness/` (files are named `test_harness_*.py`: a test package called `debug_harness` would shadow the
real one). The `dh` fixture builds the real container on the fake, a `ManualScheduler` and a temporary home.

| File | Checks |
|---|---|
| `test_harness_architecture.py` | the layering, the kit's boundary, no hardware libraries, form rules for Design Studio |
| `test_harness_designstudio.py` | `designstudio/DebugHarness.qmlproject` points at what exists, and every form loads on its own |
| `test_harness_fake_gateway.py` | the fake behaves as HARNESS_API.md says |
| `test_harness_config_form.py`, `test_harness_states.py`, `test_harness_tree.py` | the pure logic |
| `test_harness_plan.py` | the plan before a run: shown, started, discarded, gone stale |
| `test_harness_viewmodels.py`, `test_harness_safety.py`, `test_harness_restart.py`, `test_harness_router_and_files.py` | user behaviour through the ViewModels: sessions, runs, aborts, edits, profiles, quitting, restarts |
| `test_harness_window.py` | the real QML window, where any QML warning fails the test |

`tests/unit/test_architecture.py` (SiBench's) also checks that SiBench never imports the harness.
