# Debug Harness — requirements

**Status:** draft for review, 2026-12-12. Nothing here is agreed until the user, the station owner and the owner of
the test framework (`labate`) have reviewed it. The Station API additions it needs are proposed in
[HARNESS_API.md](../HARNESS_API.md), the one API for every harness UI, which moves into
[STATION_API.md](../STATION_API.md) once agreed; the shared test-sequence library in section 5 is a proposal for the
framework.

**What this is.** Our requirements for the Debug Harness: a desktop tool in which a validation engineer sets up a
station and DUT, picks test instances, and runs one instance or a test sequence at one condition
(temperature, soak, rail voltages), while seeing progress, results and the state of the bench. It replaces
editing the procedural `debug_test_harness` script by hand.

**Where it came from.** A customer supplied a prototype (one PyQt5 file), a requirements draft and an API contract
draft. We don't ship any of that. The two drafts are kept locally in `docs/debug_harness/reference/` (transcribed
from photos; ignored by git, as they are the customer's material, not ours to publish) and were read for the
**function** each item asks for. This document restates that function in our own terms and fits it into our
system: the station service, the Station API (JSON-RPC 2.0 over TCP), `station_protocol` / `station_client`, the
framework's test-sequence format (`TestSequenceLibrary.xsd`), and the SiBench GUI's layering and style. Appendix A
shows where every customer requirement went, and section 3.1 lists what we deliberately do differently and why.

Two other sources shaped it. The first is the framework code that reads and runs sequences today (`labate`: `utils/env_preset.py`,
`harness_common/harness_utils/config_utils.py`, `sequence_utils.py`, `test_utils.py`, the harness `conftest.py`;
appendix B); the library and the service must behave as it does. The second is the *Characterization UI API
contract* (`docs/source/characterization_ui_api.md` in the characterization repository; a design, not implemented).
It is the proposed backend API for the Sequence Editor, which is the UI of the characterization harness for RF and
MCU validation. Section 3.2 lists what we take from it.

**Words.** *Must* is a requirement. *Proposed* marks a design choice of ours that still needs a yes. **Q-n**
points to an open question in section 12.

---

## 1. Users and scope

**User:** a validation engineer debugging tests at a configured station, often editing a test or its instance and
rerunning it many times in one sitting.

**In scope:**
- the workspace: finding it, checking it, listing its test types and test instances;
- viewing, editing and validating test instance XML;
- the run configuration: DUT, power, instruments, chamber behaviour, results database, hardware settings, output;
- saved profiles (configurations);
- test sequences in the framework's `ArrayOfTestSequence` format: opening, editing and saving them, including ones
  made with the Sequence Editor;
- opening a session (station, power, DUT, framework session) and running one test instance or a test sequence in
  it, or doing all of that as one run that cleans up after itself;
- live progress, test output, results, failures and cleanup outcomes;
- a diagnostics view: a safe snapshot of the session, the modules a run imported, firmware changes;
- launching SiBench on the session's DUT, and an explicit DUT disconnect.

**Out of scope for this release** (same as the customer's): writing tests, unattended or scheduled (CI) runs,
station administration, editing DUT/station/calibration source configuration files, several users at once on one
harness, and running on a remote station. Characterization planning (rules, tags, sweeps, coverage) stays in the
Sequence Editor (the characterization harness), which also runs sequences whose conditions change from one
instance to the next or sweeps several. In the Debug Harness a run has exactly one condition, the one in the
configuration (H-CFG-1); the harness edits a sequence's instance list and overrides only.

## 2. How it fits our system

```
 Debug Harness GUI ─┐                                              ┌──►  DUT library, instruments (as today)
 Sequence Editor   ─┼── TCP loopback, JSON-RPC 2.0 ──►  station ───┤
 SiBench GUI       ─┘   (station_client)                service    └──►  test runner: the framework (labate),
                                                                         test classes, framework session
        └──────────── all read, check, expand and write test sequences with ────────────┘
                      the shared test-sequence library (section 5)
```

The harness is one more client of the station service, as [STATION_API.md](../STATION_API.md) already plans
(its intro, and open items 7, 8 and 12). It speaks protocol 2 through `station_client`, adds its methods to
`station_protocol` (a new `session` group and changes to the `tests` group, section 7), and identifies itself in
`sys.hello` as `client: "debug-harness"`.

| Who owns it | What |
|---|---|
| **Station service** | All hardware: instruments, power, DUT connections, the chamber. Running test code. The framework session and data streamer. Facts, locks, requires checks, activities, events. Reading the workspace (test discovery, instance files at run time, firmware fingerprints, imported modules). |
| **Shared test-sequence library** | The one definition of the test-sequence and test-instance formats: the typed model, reading, writing, checking against the XSD, version migration, and expanding a sequence into the runs it means (section 5). No Qt, no hardware, no network. |
| **Harness GUI** | Presentation. The user's own files: profiles, settings, recent paths, its own logs. Editing instance and sequence files (through the library). Checking a configuration's fields before sending it. Launching SiBench. |

The GUI never imports `BenchUtils`, `BenchPowerUtils`, the DUT library, instrument drivers, test classes or the
framework's session API. The service never reads the GUI's profiles or settings; what it needs from them is sent
in the call.

## 3. Where we differ from the other designs, and why

### 3.1 The customer drafts

| Customer draft | Ours | Why |
|---|---|---|
| Its own runner process and protocol (JSON Lines over the runner's stdin/stdout) | The station service and the Station API | One owner for the bench hardware. Two processes driving the same instruments and DUTs can't keep "one hardware operation at a time"; the station already has the locks, transport, versioning, events and errors; SiBench and the harness can then work on the same DUT. |
| A runner process the GUI starts, with crash isolation | The station service, a separate process already, must keep test code from taking it down (H-RUN-9) | Same goal, isolation is the service's job. How it isolates test code is the station owner's design (Q-1). |
| One harness-wide state machine of ten states | Per-position facts (`dut_connected`, `activity`, `fault`, new `session`) and requires tags; the GUI shows the ten-state label derived from them (section 8) | That's how every other part of the station works, and it stays right when SiBench is connected too. |
| Its own sequence files (named lists of test + instance), its own plan type, a temperature setpoint list | The framework's `TestSequence` format, through the shared library (section 5). A run is always a `TestSequence`; conditions come from its `env-preset` | The framework already runs this format and the Sequence Editor already writes it. A second format would mean a second parser, a second validator and converters between them. |
| `run_test`, `run_sequence`, `run_plan` | One `tests.resolve` that turns a `TestSequence` into a plan, and one `tests.run` that runs it (3.2) | A single test is a sequence with one instance; the configuration's one condition is sent as the sequence's one `env-preset` row. |
| `script_owned` vs `reuse_initialized` as a plan field | Two methods: `tests.run_once` (open, run, clean up in one activity) and `tests.run` (in an open session) | The requires table is per method, so the GUI can enable each button from it; `run_once` cleans up in the service, so it still happens if the GUI dies mid-run. |
| Typed input overrides on an invocation | `TestInstanceOverrides` (`<prop name="SECTION.name" value="…">`) from the format | Already in the format and already used by the runner. |
| Cleanup closes instruments and disconnects the DUT | The session releases only what it set up: it powers down rails it powered, disconnects the DUT only if it connected it, and leaves station instruments connected | The station owns instruments for its whole life, and another tool may be using the DUT. "Only what this run powered" is the customer's own rule for power, applied to the rest. |
| Wire style: UPPERCASE enums, UUIDs, RFC 3339 times, durations in ms, minutes for soak/timeout | Station API conventions: lower-case enums, activity ids, unix-second `ts`, seconds (`hold_s`, `timeout_s`), Hz | One style across the API. The GUI shows minutes where engineers think in minutes. |
| Its own error codes | Station API reasons (`wrong_state`, `invalid_params`, `busy`, `not_found`, `hardware_error`, ...); `CONFLICT` is a GUI-only file check | Clients branch on `data.reason`; one set for every tool. Mapping in [HARNESS_API.md](../HARNESS_API.md) section 11. |
| Event replay from a last event id | `seq` gap → `sys.status`, plus `activity.result` to fetch a finished run's result (new) | The Station API's way of resyncing. Complete test output is in the run's log file, so a replay of output lines isn't needed. |
| Instruments initialised by each run | Instruments are the station's; a session checks the roles it needs are there and may reset them (Q-4) | Same as the cleanup row. |

### 3.2 The characterization UI API proposal (the Sequence Editor's backend)

The Sequence Editor is the characterization harness's UI for RF and MCU validation, and this proposal is the API
between it and the characterization backend. Its job is the same as the Debug Harness's runs: pick tests, DUTs,
conditions and saved sequences; check them and expand them into a plan; run it; report. The proposal uses HTTP. Its own
text says a desktop UI may call an equivalent service as long as it uses the same request and response models, so the
models are what matter, not HTTP.

So both UIs need the same backend. Building it twice, once as a separate HTTP service for the Sequence Editor and once
inside the station for the Debug Harness, would mean two plan builders, two run loops and two owners of the same
bench. We take the proposal's models into the Station API's `tests` methods (section 7), and **both** the Sequence
Editor and the Debug Harness use them (Q-22). The Debug Harness adds sessions and debugging on top (the `session`
group). The Sequence Editor adds characterization planning (rules, sweeps, coverage) on its own side, and sends the
`TestSequence` it produces.

| From the proposal | Here | Why |
|---|---|---|
| A preview builds an immutable plan with an id; starting a run names that plan | `tests.resolve` returns a `plan_id`; `tests.run` / `tests.run_once` take it (HARNESS_API sections 5, 6) | What the user saw is exactly what runs, and inputs are pinned once, at resolve. Replaces our earlier design (send the sequence again, freeze it on accept). |
| A plan runs at most once; repeating the start returns the same run (`Idempotency-Key`) | Starting a plan that has already started returns the same `activity_id` | Safe to retry after a lost connection. The plan id does the key's job. |
| A static exclusion is a diagnostic, not a step; a runtime skip is a step status | An `issue` with severity `info`; step status `skipped` with its reason | The plan says why an instance won't run at a condition without padding the step list. |
| Order strategies `MINIMIZE_NOTHING`, `MINIMIZE_STATES_ASCENDING`, `MINIMIZE_STATES_DESCENDING`, `MINIMIZE_NUMBER_TRANSITIONS` | The `order` of `tests.resolve`; the expansion (L-6) | They are the runner's own (`TestOrderStrategy`), so the expansion has to produce the runner's order. |
| A typed run condition: temperature, soak, channels (voltage, optional current limit), optional split enable | The library's condition row (L-2) and its JSON | The same fields the runner's `env-preset` parser produces. In Station API units: `soak_s`, not minutes. |
| Run outcomes `succeeded`, `completed_with_failures`, `failed`, `cancelled`, `interrupted`; step statuses including `skipped` and `interrupted` | `RunResult.outcome` and step `status` (HARNESS_API section 3) | Keeps a test failure, a run that couldn't proceed and a run cut off by a crash apart. |
| After a backend crash, begun work is `interrupted`, never passed; an accepted run stays queryable | H-RUN-9, H-OUT-2: the service keeps run records on disk | A long characterization run must survive a service restart, at least in its record. |
| Direct run: conditions plus tests with `defaults` or saved inputs | Single-instance run (H-RUN-3), Q-17 | Same need. Ours builds a one-instance `TestSequence`. |
| Profiles are defined by the station; the UI can't send driver names, DLL paths or module names | Q-5; whether a condition's rails reach the supplies is station policy (H-RUN-3a) | Agrees with the station owning the hardware. |
| Not taken: HTTP, and polling every 1–2 s with ETags | JSON-RPC 2.0 with events | The Station API's transport, as for every tool. Events give progress without polling. |
| Not taken: sequence drafts with revisions kept by the server | The GUI edits the user's files through the library, with a SHA-256 check (H-XML-4); the plan pins the content | The files are the user's and are shared with the Sequence Editor. The station needs only their content, at resolve. |
| Not taken: several attempts per step | One attempt per step | No automatic retries (H-RUN-12). |
| Not taken yet: paged result records and artifact download | Results go to the results database and the output folder, as today (H-OUT-1) | Part of Q-22. |

## 4. Architecture requirements (the GUI)

- **H-ARCH-1 Its own package.** The GUI is its own package, `src/debug_harness` (Q-11). It imports
  `station_client`, `station_protocol`, the shared test-sequence library, the bench kit `bench_kit` and the
  standard library, never `sibench_ui`; and `sibench_ui` never imports it. Tests check both directions.
  `bench_kit` (Q-23) holds the front-end plumbing both station GUIs use: `Call`, the schedulers, `Event`, the
  ViewModel base and list model, zoom, and the QML theme and base components (`BenchKit.Theme`,
  `BenchKit.Components`). It imports no application, and what only one tool uses stays in that tool. Nothing is
  shared with the characterization harness's front end (the Sequence Editor), which lives in another repository.
  How both harness front ends sit on the shared backend, and the vocabulary they share, is in
  [../HARNESS_FRONTENDS.md](../HARNESS_FRONTENDS.md).
- **H-ARCH-2 Same layering as SiBench.** QML (`.ui.qml` forms for layout, `.qml` wrappers for bindings) →
  ViewModels → services → gateway ports → state/stores/models. No PyQt5 below the ViewModels; ViewModels never
  call the station; only services do, through ports. Checked by an architecture test like
  `tests/unit/test_architecture.py`.
- **H-ARCH-3 Testable without hardware.** Every port has a fake. The harness is developed and tested against a
  fake station reached **only over TCP**, like SiBench's API gateway tests. Until the protocol 3 methods exist in
  `station_protocol`, the fake is in-memory behind the same port (decided 2026-12-12); the TCP fake replaces it
  then. Tests that need a real bench are kept
  apart from unit tests and marked.
- **H-ARCH-4 Typed boundary.** Station calls use the `station_protocol` dataclasses, and sequences use the shared
  library's model; only JSON crosses the wire. Python 3.10 (the product's version): `str` + `Enum`, no
  `StrEnum`. Public modules type-check strictly.
- **H-ARCH-5 No second copy of the format.** The harness reads, writes, checks and expands sequences and instance
  files only through the shared library. It has no XML code of its own for them.
- **H-ARCH-6 Its docs move with it.** Everything about the harness lives in `docs/debug_harness/`, so the
  package and its docs can be split into their own repository later.

## 5. The shared test-sequence library (proposed)

### 5.1 Why

The test-sequence format is defined today by `TestSequenceLibrary.xsd` (schema version 1.2, with
`env_preset.xsd`) in `labate/input_models`, and is read by the framework's runner. Several tools write it, and
each has its own idea of it:

- there are two copies of the schema (`input_models\TestSequenceLibrary.xsd` and `TsXMLModel\TestSequenceLibrary.xsd`);
- the Sequence Editor builds the XML by joining strings and doesn't check it against the XSD, so it writes tags
  the schema doesn't allow (`<Conditions>`, `<Splits>` and `<ConditionSettings>` inside `TestInstance`) and rail
  values in a different form from the runner's files (`3.3` against `1.8@0.04`);
- the customer's prototype edits instance XML as raw text and checks only that it's well-formed;
- several values are text the XSD can't check: JSON in `Include` / `Exclude`; the whole `env-preset` table,
  which `env_preset.xsd` types only as a string, so its rules exist only in the runner's parser
  (`labate/utils/env_preset.py`, appendix B); `prop value`, whose type is a .NET type name in the instance file
  (`System.Double`, ``System.Collections.Generic.List`1[System.Double]``);
- the schema's `soak-time-min` attribute isn't read by the runner: the soak comes from the table's second column,
  in minutes, whatever its header says;
- the runner takes the test class from the second dot-separated part of `TestInstanceName`, so the instance naming
  convention matters at run time but nothing checks it;
- the runner skips sequence files it can't parse without saying so;
- test instance files (`Root/TESTS/TEST`, appendix B) have their own revision (`test_schema_rev_major/minor`)
  and no schema we've seen.

Appendix B records what the formats look like today.

Every tool that writes the format must agree with the runner, so the format is defined and implemented **once**
and every tool uses that implementation.

### 5.2 Requirements

- **L-1 One schema, one owner.** The XSD in `labate/input_models` is the single source of the format. Any other
  copy is removed, or generated from it and checked identical by a test. Changing the format means changing that
  XSD and releasing a new library version.
- **L-2 Typed model.** Frozen dataclasses for every element of the schema: `ArrayOfTestSequence`,
  `TestSequence`, `TestGroup`, `TestInstance`, `TestInstanceOverrides` / `prop`, `ActionBlockInstance`,
  `Conditions` (`env-preset`, `release_dir`, `action_block_dir`), `Limit`; the standalone `presets` document
  (`env-preset` list with `active-preset`); and test instance files (`TEST` with its attributes and its
  `TEST_PROPERTIES`, `MEAS_SETTINGS`, `RADIO`, `HW_CONFIG` sections of `prop`s). Values that the XML holds as text
  are parsed into types in this one place: `Include` / `Exclude` into lists of condition filters; `env-preset`
  into typed condition rows `{temperature_c, soak_s, channels: [{name, voltage_v, current_limit_a?}],
  split_enable?}` by exactly the runner's rules (appendix B; the runner keeps channel cells as text, the library
  parses them as numbers and reports a cell that isn't one); `prop value` into the type its .NET type name gives (`System.Double` →
  float, `System.Int32` → int, `System.Boolean` → bool from `True`/`False`, `System.String` → str,
  ``List`1[System.Double]`` → list of float). A type name the library doesn't know is kept as text and reported
  as a warning, never guessed.
- **L-3 Read and write without loss.** Reading a valid file and writing it back without edits gives an
  equivalent file: elements a tool doesn't use (action blocks, `Limit`, `Comments`, `FolderID`, deprecated
  fields) are kept, never dropped. Writes are atomic (temporary file, then replace), UTF-8, and always valid
  against the XSD; the library refuses to write a model that wouldn't be.
- **L-4 Checking.** One `check()` returns every problem, each with a path (`TestGroup[0].TestInstanceList[2].Include`)
  and a message: XSD validity; well-formed JSON and lists in text fields; `env-preset` rows that match their
  header, each with a temperature, a soak and at least one channel (the runner's rule for sequences); numbers that
  are finite; `Include` / `Exclude` keys that are columns of the `env-preset`; instance files that exist in
  `release_dir`; every `TestInstanceName` of the form `T.<class>.…` whose class is the instance file's
  `test_class`; every override `SECTION.name` exists in that section of the instance file, and its
  value parses as that `prop`'s type. Instances whose inputs live in a Python module instead of the file
  (`class_definition` / `test_inputs_module` / `test_input_instance`) can only be checked by the station, which
  imports the module (`tests.resolve`; Q-8). Deprecated fields are reported as warnings. The station, the harness and the editor show the same messages for the same file.
- **L-5 Versions.** Every file the library writes carries the format version. The library knows which versions
  it reads, migrates older ones explicitly (and says so), and refuses newer ones with a clear message. The station
  reports which versions its framework runs (`tests.list`), so a tool can't send a file the station can't run. How
  the XSD's `version="1.2"` relates to the files' `version` attribute (default `1.0.0`, often absent) is Q-20.
- **L-6 One expansion.** One function takes an `ArrayOfTestSequence` (one `TestSequence` per DUT position) and an
  order strategy, and returns the ordered steps they mean. For every strategy it gives the same order as the
  runner's `build_test_order`: `MINIMIZE_NOTHING` keeps each DUT's condition order, and the other strategies order
  temperatures across the DUTs so the chamber changes less often. Each step is a DUT position, a condition, and a
  selected instance of a selected group (in file order) whose `Exclude` doesn't name that condition's temperature,
  with its overrides (the runner's rule, appendix B; `Include` and the deprecated lists aren't applied). An instance excluded at
  a condition is reported as an `info` issue, not a step. The station runs exactly these steps, the harness shows
  them as the plan (H-RUN-5), and the Sequence Editor can show coverage from them. Splits take part once their
  meaning is settled (Q-16). It is best if the runner itself uses this function (L-9), so the two can't drift
  apart.
- **L-7 Same model on the wire.** The library converts its model to and from JSON, and generates a JSON Schema
  for it. `station_protocol` uses that type for `tests.run`, so a sequence crosses the wire with the same fields
  and checks as on disk; no separate wire type for plans.
- **L-8 Small and safe to depend on.** Pure Python, no Qt, no hardware or network access, no imports of any tool.
  Its only dependency beyond the standard library is an XSD validator (Q-21). Unit tests cover every element,
  the sample files from the framework repository, round trips, migration, and expansion compared with the
  runner's `build_test_order` for every strategy.
- **L-9 Who uses it.** The station service (to accept and expand a run), the framework's runner if its owner agrees
  (Q-21), the harness GUI, the Sequence Editor, and SiBench's Tests page.

### 5.3 Consequences for other tools (separate changes)

- **Sequence Editor (the characterization harness UI):** runs through the same `tests.resolve` / `tests.run` as the
  Debug Harness (3.2), with `stop_on_failure: false` and an order strategy of its choosing, instead of a backend of
  its own. It writes through the library. What that means for its front end (one XML document plus a planning
  sidecar, soak in minutes) is in [HARNESS_FRONTENDS.md](../HARNESS_FRONTENDS.md) section 5. Per-test condition choice becomes `Include` / `Exclude`; splits
  follow Q-16; per-condition property settings, which the format can't hold per condition yet, are written as one
  `TestInstance` per group of conditions sharing the same settings, each with its own `Include` and
  `TestInstanceOverrides`, until the format has a field for it (5.4).
- **SiBench Tests page:** moves to the new `tests.list` / `tests.run` shapes (section 7) at the same time as the
  harness.

### 5.4 Proposals for a later format version (for the framework owner)

Not needed for this release; listed so they're decided once, in the XSD, rather than worked around in each tool:
typed `Include` / `Exclude` elements instead of JSON text; typed `env-preset` rows instead of comma-separated
text; typed `prop` values; per-condition overrides; one test-time field instead of three; removing the deprecated
include/exclude lists. Also, for the runner: apply `Include` and every key of an `Exclude` row (today only
`Temperature` counts, appendix B), or drop them from the schema; and break ties in `MINIMIZE_NUMBER_TRANSITIONS`
by file order, as the library does, so the order is the same on every run.

## 6. Functional requirements

### 6.1 Workspace and tests

- **H-WS-1** The harness works in the station's workspace. The service reports the workspace root and whether it's
  valid; if markers or folders are missing it says which, in words the user can act on. What the markers are is
  Q-2.
- **H-WS-2** The test list comes from the service (`tests.list`): every test type (`TestType`, e.g.
  `FrameworkTest`) in the workspace, sorted, with its display name and source path, and the test instance files
  in the workspace's instance folders (`release_dir`s), each with its name (`test_name`, which a sequence's
  `TestInstanceName` refers to), path, test class, DUT name, description (`test_inst_description`) and whether
  the library finds it valid. Listing never imports test code.
  Files it couldn't read are listed as issues; the list still loads.
- **H-WS-3** The user may also open an instance or sequence file anywhere; it is then shown with its full path and
  marked as outside the workspace.
- **H-WS-4** Listing and checking happen in the background; the window stays usable and shows that a scan is
  running.

### 6.2 Instance XML

- **H-XML-1** Show the selected instance file with XML syntax highlighting and let the user edit it.
- **H-XML-2** Check it with the library (L-4) while editing and before save; problems are shown at their line.
- **H-XML-3** Saving keeps the file's encoding and line endings and never leaves a half-written file.
- **H-XML-4** The editor remembers the file's SHA-256 when it loads it. Before saving, if the file on disk has
  changed since, the user chooses: reload (losing their edits) or overwrite. Edits are never dropped silently.
- **H-XML-5** Before a plan is resolved, unsaved edits to any instance it uses are saved first (H-XML-3, H-XML-4
  apply). The GUI sends the SHA-256 of each instance file it has open. The service reads every instance file once at
  resolve, refuses if a hash differs, and the plan uses that content for the whole run (H-RUN-6).

### 6.3 Configuration and profiles

- **H-CFG-1 What can be set.** One form replaces editing `harness_settings`:
  - **DUT:** position (1–4), kind (`efr32` / `efx`), DUT config file (empty = station default), whether to use
    the DUT's real serial number;
  - **station config file** (empty = station default; whether a session may choose another one is Q-5);
  - **power:** power the DUT up or not, use the power switch or not, and for each rail the session powers up its
    voltage V, current limit A and whether it's enabled. The rails and their supply channels come from the
    station's DUT config for the position (its environment map), so the user sets values, not names;
  - **instruments:** the roles the run needs, reset them or not, use calibration or not;
  - **chamber:** simulated or real, tolerance °C, timeout, return to room temperature at the end and what room
    temperature is (default 25 °C);
  - **the condition:** one temperature °C and one soak time (minutes) for every run, whether it's one instance or a
    sequence (H-RUN-3); its rail values are the power settings above. There is one condition, not a list: the
    user can't pick several temperatures, and conditions don't change between instances. Sweeps are the
    characterization harness's job;
  - **results database:** on/off, queue name, and the name of the stored credential (never the credential);
  - **hardware:** RF port, HFXO mode and frequency (MHz), temperature compensation, DC-DC mode, CTUNE code, set
    CTUNE from the hardware config or not (allowed values: Q-6);
  - **output folder**, and the **reload folders** (H-DIAG-3).
- **H-CFG-2 Checked before use.** The GUI checks every field as the user edits: required fields, ranges, allowed
  values, finite numbers, unique roles, a credential name and queue when the database is on. What only the station
  knows (the rails it has, how many positions the DUT config lists, which instrument roles exist) is checked by
  `session.check` (section 7) before anything touches hardware. Every problem is shown next to its field, all at
  once, not one at a time.
- **H-CFG-3 Nothing is coerced.** A malformed value stays as typed and is marked invalid; it is never quietly
  replaced. The configuration autosaves as a draft with its validation state, so invalid input isn't lost, and a
  draft that isn't valid can't be used to start anything.
- **H-CFG-4 Profiles.** The user saves the configuration under a name and loads a saved profile. A
  profile also remembers the last instance and sequence file. Profile files carry a schema version; loading an
  older version migrates it explicitly, an unknown version is refused with a clear message; writes are atomic.
- **H-CFG-5 Secrets.** The results-database credential is kept in the Windows credential store under a name; the
  profile, the GUI's logs, exports and error messages hold only that name. The GUI offers to store or replace the
  credential. Which account's store the service reads is Q-7.
- **H-CFG-6 Last selection.** The last selection and recent paths are remembered. A remembered file that no
  longer exists is shown as missing, never as selected and valid.

### 6.4 Test sequences

- **H-SEQ-1 The format.** A sequence is a `TestSequence` file in the framework's format, read and written only
  through the shared library (section 5). Files made with the Sequence Editor or by hand open the same way.
- **H-SEQ-2 Editing.** As in the prototype's Sequencer: the user creates a sequence (New), selects a saved one,
  saves it under a name (Save As) and deletes it, and edits the instance list: add instances (several at once, or
  by browsing), remove, move up or down, clear. Whether the GUI edits overrides is Q-25.
  Conditions aren't edited here: a run uses the configuration's (H-CFG-1). A file's own `env-preset` and
  `Include` / `Exclude`, such as one the characterization harness wrote, are kept unchanged when saving and shown
  read-only, with a note that this run uses the configuration's condition instead (Q-24).
  Everything else in the file (action blocks, `Limit`, `Comments`, fields the harness doesn't show) is kept
  unchanged (L-3), and shown read-only where it's useful to know it's there.
  Sequences are files in the harness's own folder, saved as each change is made. The schema needs at least one
  instance in a file, so a new sequence is written with its first instance, and one emptied keeps its last file
  until an instance is added again.
- **H-SEQ-3 Checked before it runs.** The library's check (L-4) and the service's `tests.resolve` run before a
  sequence starts; the user sees the whole effective plan (H-RUN-5) with problems marked per instance. A sequence with problems doesn't start.
- **H-SEQ-4 Stop on first failure.** Steps run one after another in the plan's order (L-6). In the harness the first
  failure or abort stops the run (v1 has no "continue on failure"). The result shows every step's status (H-OUT-1),
  including which one was running when it stopped. The API also carries `stop_on_failure: false` for clients that
  finish a plan through failures, as characterization runs do (`completed_with_failures`); the harness always sends
  `true` in v1.

### 6.5 Sessions and runs

- **H-RUN-1 Two ways to run, always visible.**
  - **One-shot run** (`tests.run_once`): the script's behaviour. One action sets up (H-RUN-2), runs the
    sequence, and cleans up (H-RUN-7), all in one activity in the service.
  - **Session** (`session.open`, then any number of `tests.run`, then `session.close`): set up once, run instances
    and sequences many times, clean up when the user closes it.
  The window always shows which mode is in use and the position's state (section 8). Buttons are enabled from the
  same requires tags the service checks, and the service refuses anything else with `wrong_state`.
- **H-RUN-2 Setting up, in this order,** each step reported as progress and recorded:
  1. check the configuration and the sequence (as `session.check` / `tests.resolve`);
  2. start the results-database streamer, if on, before any station or test work;
  3. check the requested instrument roles are present; reset them and load calibration if asked;
  4. resolve the station and DUT config files (empty = station default) and check the position is one the DUT
     config lists;
  5. if the DUT isn't connected: apply the rails if "power up" is on (remembering that this session powered
     them), then connect the DUT (remembering that this session connected it). If it's already connected with the
     same config, use that connection and record that the session didn't connect or power it;
  6. open and activate the framework session with the serial-number, output and database settings;
  7. apply the rail values to the DUT environment globals and apply the hardware settings;
  8. report ready.
  If a step fails, the steps already done are undone as in H-RUN-7, and the result says which step failed and why.
- **H-RUN-3 What runs.** Every run is a `TestSequence`:
  - running a sequence file sends that sequence's instances and overrides with the configuration's one condition
    (H-CFG-1) as its only `env-preset` row and no `Include` / `Exclude`, built with the library;
  - running a single instance sends a sequence the GUI builds the same way, with that one instance.
  Either way there is one step per instance. Whether a test type can run with no instance file (the test's own
  defaults) is Q-17.
  The service applies the condition (H-RUN-3a) before the first step, then runs the steps in order (L-6).
- **H-RUN-3a Applying a condition**, as the runner does today (appendix B). Update the framework session's
  environment (temperature and rails). With a real chamber, if the temperature differs from the last setpoint: set
  it, wait until it's within tolerance (giving up after the timeout), then soak for the condition's soak time
  (0 = no soak). If the temperature is the same as the last setpoint (for example the previous run's), don't set
  it or soak again. This follows the
  semantics of `instruments.chamber.set_temp` / `wait_stable`. With a simulated chamber the soak is 0, and the
  run reports that no physical temperature change happened. Whether the condition's rail values are applied
  to the supplies or only recorded is the station's policy for the position, and the plan shows which (Q-15). The
  MCU harness only records them today and leaves the voltages to the tests.
- **H-RUN-4 Overrides** (if the GUI edits them at all: Q-25). Overrides are the instance's `TestInstanceOverrides`. The user edits them in the
  sequence (H-SEQ-2) or for a single instance, picking from the `prop`s the instance file declares, each shown
  with its section, type and default value and edited with a control for that type (number, yes/no, text, list).
  The library checks names and value types (L-4), and the service checks them again against the test when it
  accepts the run. For instances whose inputs live in a Python module, the GUI accepts a free `SECTION.name` and
  value, and the check comes from `tests.resolve` (Q-8).
- **H-RUN-5 Plan shown before it runs.** Before starting, the service resolves the sequence into a plan
  (`tests.resolve`, no hardware touched). The GUI shows:
  - the resolved config files and position, and the order strategy;
  - the condition (temperature, soak, rails) and the steps (L-6), one per instance;
  - whether the DUT or chamber is simulated, whether rails are applied, and any instance the simulation policy
    substitutes.
  The user starts that plan from this view. What the simulation policies are is Q-9; which `TestSequence` of a file
  a one-position session runs is Q-18.
- **H-RUN-6 Everything frozen at resolve.** The plan fixes the configuration, the resolved paths, the sequence,
  the content of every instance file, the overrides, the condition, the order and any substitutions, and has an
  id. Starting a run names that id, so what runs is exactly what was shown. Edits made after resolve need a new
  resolve. A plan runs at most once, and plans expire (Q-10).
- **H-RUN-7 Cleanup.** At the end of a one-shot run, or when a session closes, the service attempts each of
  these once, even if an earlier one or the run itself failed, and reports each outcome:
  1. save and flush results, write the DUT information if it's available;
  2. set the chamber to room temperature (real chamber, "return to room" on, normal completion only);
  3. disconnect the DUT if this session connected it;
  4. power down the rails this session powered, and only those;
  5. stop any chamber activity the session started;
  6. close the results-database streamer.
  The result keeps the original failure (if any) and every cleanup outcome; it never reports success when the run
  or any cleanup step failed. Per-step time limits are Q-10.
- **H-RUN-8 One hardware operation at a time per position.** A position has at most one activity (opening,
  running, closing, refreshing firmware). A second one is refused with `wrong_state`; the GUI disables the
  buttons while one runs, and never sends the same action twice from a double click.
- **H-RUN-9 Test code can't take the station down.** A test that crashes or hangs must not stop the station
  service or affect other positions. If the code running a session's tests dies, the service sets the position's
  `fault` with cause `runner_crashed`, ends the session, ends the activity with that error, and treats the bench
  state as **unknown**: it doesn't assume anything was powered down or disconnected. The run's outcome is
  `interrupted`, and a step that had started but not finished is `interrupted`, never passed. The same holds if the
  service itself stops during a run: on restart it reports that run as `interrupted`. (Requirement on the service;
  how: Q-1.)
- **H-RUN-10 Cancel.** The user can abort a running activity (`activity.abort`). The GUI shows "abort requested"
  as soon as it asks and "aborting" once the position's `activity` fact says so, then the final result. Abort is
  cooperative; a test that can't be interrupted runs until it ends, and the GUI says so. Nothing in the GUI
  suggests that killing a process makes the hardware safe.
- **H-RUN-11 Recovery.** After a fault, the user can recover the position (`sys.recover`) after confirming; the
  confirmation says the bench state is unknown. Recovery never reruns any work. Then the user opens a new session.
- **H-RUN-12 No automatic retries** of power, DUT connect/disconnect, station setup or test runs, by the GUI or
  the service. (An action block's `RetryCount` is the framework's own behaviour inside a test run and is not
  affected; Q-19.)
- **H-RUN-13 Closing the window** with a session open asks the user to close the session (and abort a running
  test first) or to cancel closing; the window never closes leaving a session silently open. What happens to a
  session whose GUI crashed is Q-12.
- **H-RUN-14 Asked at startup.** *Added 2026-12-14 at the user's request.* When the window opens, it asks which DUT
  position to work on, with the one used last time chosen and what the station says about each (free, in use,
  faulted). **Connect** makes it Setup's position and, once the station has answered and the DUT config has
  arrived, opens a session there with the configuration on Setup, as Open session does: the DUT is connected
  (and powered, if Setup says so) and the instruments are checked while the rest of the window loads. If a session
  can't open (the configuration has errors, or the position has a fault, a session or an activity), nothing is
  opened, the status line says why, and a configuration with errors shows Setup. It isn't tried again by itself
  (H-RUN-12). **Not now** leaves the window with no session.

### 6.6 Results, output and logs

- **H-OUT-1 Result of each step:**
  - its id and position in the plan, the DUT position and the condition with its values;
  - the test group, instance name and test class, and the instance file's hash;
  - the status: `passed`, `failed`, `error`, `skipped` (with the reason), `cancelled` or `interrupted`;
  - the start and end time;
  - on failure, the phase it failed in, the exception type, a message, and the path to the full traceback in the
    run log.
  Shown live as each step ends and kept in the GUI until the next run.
- **H-OUT-2 Result of the whole run:**
  - the outcome: `succeeded`, `completed_with_failures` (only with `stop_on_failure: false`), `failed` (the run
    itself couldn't proceed), `cancelled` or `interrupted`;
  - every step's result and the cleanup outcomes (H-RUN-7);
  - whether results were sent to the database, and whether that worked.
  The service keeps each run's record on disk until it expires (Q-10), so `activity.result` still answers after a
  reconnect or a service restart. The GUI uses it when it missed `activity.finished`.
- **H-OUT-3 Test output:** stdout and stderr of the test code stream to the GUI's console, tagged with the run,
  the stream and the time. The console keeps a bounded number of lines; if the service had to drop output lines
  under load it says how many. Status and result events are never dropped.
- **H-OUT-4 Complete logs on disk.** The service writes each run's complete output and tracebacks to a log file
  on the station (path in the result). The GUI writes its own structured log: time, severity, component, run id,
  event, safe context. Both rotate; sizes and retention are Q-10.
- **H-OUT-5** Errors are shown with a copy button, and say what to do next where there is something to do.

### 6.7 Diagnostics

- **H-DIAG-1 Snapshot.** On request, a point-in-time view of the workspace, the configuration in use,
  calibration/power/temperature settings, the current sequence and instance, the DUT, the session and the
  instruments. It comes from what the service already holds (facts and `session.info`); taking it never talks to
  the DUT or instruments. Sections that aren't available are marked, not omitted silently.
- **H-DIAG-2 Safe to share.** Every field in the snapshot comes from an allowlist defined with the types; anything
  not on it (credentials, environment, raw framework objects) never leaves the service. Export as text or JSON
  with the time and schema version; copy to clipboard.
- **H-DIAG-3 Imported modules.** For a run, the modules its test code actually imported: name, source path, and
  whether it's inside the reload folders. Display only. Modules are reloaded only from the reload folders, only
  between runs, and each reload is reported; whether that happens before every run or when the user asks is Q-13.
- **H-DIAG-4 Firmware.** The service fingerprints the configured firmware and generated bindings. Between runs
  the GUI shows whether they changed and which files. Refreshing (reloading them and reconnecting or
  reconfiguring the DUT as needed) is a user action, only when the position is idle, and its outcome is recorded.
  Firmware is never reloaded while a test runs.

### 6.8 SiBench and DUT disconnect

- **H-EXT-1 Open in SiBench.** With a session open, the user can launch SiBench on the session's position. The
  harness starts it as a separate program pointed at the same station and position, doesn't wait for it, and
  reports whether it started (and its process id). SiBench then reaches the DUT through the station like any
  client. Whether SiBench may act on the DUT while a test is running depends on STATION_API open items 3 and 9.
- **H-EXT-2 Disconnect DUT.** An explicit action, available only when the DUT is connected. The user confirms
  and gives a reason; the confirmation names the station, position and DUT and warns that a running test may fail.
  The GUI records who, when and why in its log; the station applies its reset rules. It is never used in place of
  cleanup.

## 7. Station API additions

The methods, types, events and errors the harness needs are specified once, for every harness UI, in
[../HARNESS_API.md](../HARNESS_API.md). That merged harness API puts the characterization proposal's run model and
the customer contract's session model onto the Station API. What the Debug Harness uses from it:

| Need | Harness API |
|---|---|
| Workspace, instances, input types (6.1, H-RUN-4) | `tests.list`, `tests.inputs` |
| The plan shown before a run (H-RUN-5, H-RUN-6, H-SEQ-3) | `tests.resolve`, `tests.plan` |
| One-shot run (H-RUN-1) | `tests.run_once` |
| The position's rails for the Setup page (9.3) | `session.layout` |
| Session open, run, close (H-RUN-1, H-RUN-2, H-RUN-7) | `session.check`, `session.open`, `tests.run`, `session.close` |
| Results after a reconnect (H-OUT-2) | `activity.result` |
| Diagnostics (6.7) | `session.info`, `session.firmware`, `session.refresh_firmware`, `tests.modules` |
| State shown in the GUI (section 8) | `PositionFacts.session`, tags `session` / `no_session`, fault causes `runner_crashed` / `cleanup_failed` |
| Test output (H-OUT-3) | `log.line` with `activity_id` and `stream` |
| The customer's error codes | HARNESS_API section 11 |

## 8. The state the GUI shows

The customer's ten states are a good vocabulary for the user, so the GUI shows them, derived from facts:

| Shown as | When |
|---|---|
| Unconfigured | the configuration draft isn't valid (GUI check) |
| Ready | valid configuration; no session on the position; no fault |
| Initializing | `session.state` is `opening`, or a one-shot run is setting up |
| Initialized | `session.state` is `open` and the position is idle |
| Running | a `tests.run` / `tests.run_once` activity is `executing` |
| Cancelling | that activity is `aborting` |
| Failed | the position has a `fault` |
| Recovering | a `sys.recover` call is in flight |
| Shutting down | `session.state` is `closing`, or a one-shot run is cleaning up |
| Closed | the GUI has closed its session and is exiting |

Each label comes with words, not only a colour (H-NFR-6).

## 9. User interface

### 9.1 Look and feel: SiBench's

The customer's prototype is one window of five tabs (Configuration, Test Selection, Sequencer, Console Output,
Harness Information) with Launch SiRAT, Disconnect DUT and Save / Load Profile along the bottom. We keep its
content and its flow, and present it the way SiBench does:

- **H-UI-1 Same theme.** SiBench's colours, spacing, type, icons and components: cards with headers, status pills,
  chips, the dark console, the same buttons and fields. A user who knows one tool recognises the other.
- **H-UI-2 Light and dark mode**, switched from the top bar (sun / moon) and in Settings, remembered between runs.
  Every colour comes from the theme, so both modes work everywhere, the XML editor included.
- **H-UI-3 Zoom** from 70 % to 150 % in 10 % steps: Ctrl+= / Ctrl+- / Ctrl+0, Ctrl+mouse wheel, the View menu and
  Settings, shown in the status bar and remembered. Everything scales: text, rows, tables, the editor.
- **H-UI-4 The SiBench shell:** navigation rail on the left (one page per prototype tab, below), top bar, status bar,
  and the console docked at the bottom so output is a click away from any page. It starts closed, as a strip ("▸
  Console  12 lines", with Clear while it's open) that opens and closes it, so the pages have the room. *Changed
  2026-12-14 at the user's request:* it was always open.
- **H-UI-5 Buttons say why they're disabled.** Each action is enabled from the requires table (H-RUN-1), and a
  disabled one's tooltip names what's missing ("needs an open session", "a run is in progress").
- **H-UI-6 Problems where they are.** Field errors next to the field (H-CFG-2); instance XML problems at their
  line; sequence problems at their row.
- **H-UI-7 Designable forms.** `.ui.qml` forms with layout only, as in SiBench, so the screens open in Qt Design
  Studio.

The theme, zoom and base components come from the shared `bench_kit` (H-ARCH-1, Q-23).

### 9.2 Window

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│ Debug Harness   Station LAB0021264 · Pos 2 · EFX  ● Session open   Save/Load Profile…  ☀ ⋯   │  top bar
├────┬─────────────────────────────────────────────────────────────────────────────────────────┤
│ ⚙  │                                                                                         │
│ ▤  │                              page                                                       │
│ ≡  │                                                                                         │
│ ▶  │                                                                                         │
│ ⓘ  ├─────────────────────────────────────────────────────────────────────────────────────────┤
│    │ Console ▴  (bottom dock: test output, harness log)                                      │
├────┴─────────────────────────────────────────────────────────────────────────────────────────┤
│ Session open on position 1                 LAB0021264 · release 2.4.1 · protocol 3  ·  100 % │  status bar
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

- **Top bar:** the station, position and DUT; the state label from section 8 as a status pill; the session's
  Open / Close button; **Save Profile…** and **Load Profile…**; the theme switch; and **Open in SiBench** (the prototype's Launch SiRAT, H-EXT-1),
  **Disconnect DUT** and, only while the position has a fault, **Recover** (H-RUN-11). These
  stay in reach from every page, where the prototype had them in a bottom bar.
- **Status bar:** the last thing that happened (a run waiting to start, a save that failed), the station's name,
  release and protocol, and the zoom level. *Decided 2026-12-13:* it stays this small; the workspace path and its
  check are on the Tests page, and a run's progress in the run bar (below).

### 9.3 Pages

| Page (prototype tab) | Holds | Changes from the prototype |
|---|---|---|
| **Setup** (Configuration) | Cards in two columns: **DUT** (position, kind, config file, real serial number, power up, power switch); **Power** (rails as a table: rail, supply channel, voltage, current limit, enabled); **Instruments** (roles, reset, calibration); **Chamber** (simulated, temperature and soak for the run, tolerance, timeout, return to room); **Hardware** (RF port, HFXO mode and frequency, temperature compensation, DC-DC mode, CTUNE code, CTUNE from hardware config); **Results and output** (database on/off, queue, credential name, output folder). | The rail list and supply channels come from the station's DUT config for the position (the prototype reads them from the DUT config's environment map), so the user sets values, not names. The prototype's temperature loop becomes one temperature and a soak time: a run has one condition (H-CFG-1). The AMQP URL with its password becomes a stored credential's name (H-CFG-5). Values are checked as typed, with problems next to the field. |
| **Tests** (Test Selection) | Left: the workspace's instances as a tree (suite → test class → instance) with Collapse All, and Browse… for an instance file outside the workspace. Right: the selected instance's name, path and description, and its XML in the editor (6.2), with "Changes are saved automatically before execution". Run Test, either in the open session or as a one-off run (H-RUN-1), at the configuration's condition. | The same content. XML problems are shown at their line before a run. |
| **Sequences** (Sequencer) | Top: the saved sequence picker with New…, Save As… and Delete. Left: the instance tree with multi-select, Browse… and Add Selected. Right, as in the prototype: the execution order (#, test, instance, description) with Remove, Move Up, Move Down and Clear, the condition it will run at, read-only from Setup, and Run Sequence; below it, the full width, the selected instance's XML, which can be popped out into its own window (closing it brings it back). The split between them can be dragged. | A sequence is the framework's file (H-SEQ-1). Every instance runs at the configuration's one condition; several conditions, or conditions that change between instances, are the characterization harness's job. Before it runs, the plan is shown in a popup. *Changed 2026-12-14 at the user's request:* the XML was a third column, where it was cut off; it's back below the execution order, as in the prototype, with a pop-out. |
| *No Run page* (Console Output) | The console is docked at the bottom of every page, closed until its strip is clicked (H-UI-4): set-up, each step's result with the failure of a failed one, cleanup and the outcome are written there. Above it, the **run bar** shows what this window started last (a session opening or closing, a run), what it's doing now or how it went, Cancel while a run goes, and a copy of the error or the failed steps. Run Test, Run Sequence and Run once show the plan from `tests.resolve` in a **popup** over the page, with Start and Discard. The window never changes page by itself. | *Changed 2026-12-14 at the user's request:* this was a Run page the window switched to for every activity; the prototype had only the Tests and Sequencer pages, each with its run button, and a console. The customer's requirements still ask for the plan before a run, step statuses, failure detail, cleanup outcomes and cancellation (REQ-SEQ-02, REQ-SCRIPT-05, REQ-RUN-06, -07, -08): the popup, the console and the run bar have them. |
| **Diagnostics** (Harness Information) | The snapshot as Information / Value (H-DIAG-1), Export… and Copy All (H-DIAG-2); imported modules (H-DIAG-3); firmware and Refresh (H-DIAG-4), which the customer's requirements ask for. | Filled from the station whenever a session is open, not only "after the first run". |
| **Settings** | Station address, theme, zoom, and storing the results-database credential (H-CFG-5). | Not a prototype tab: it holds what SiBench's Settings page holds, plus the credential the customer's requirements keep out of profiles. |

Actions that change hardware (open or close a session, run, disconnect, recover, refresh firmware) name the
station, position and DUT. Disconnect and recover ask for confirmation.

## 10. Non-functional requirements

- **H-NFR-1 Responsive.** No call blocks the UI thread. Scans, file I/O and every station call are asynchronous;
  long work is an activity. A test running for hours doesn't slow the window down.
- **H-NFR-2 Bounded memory.** Console lines, events and results kept in the GUI have fixed limits.
- **H-NFR-3 Reliable.** Malformed profiles, instances or sequences, files that vanish, tests that don't import,
  station errors, a lost connection and a runner crash each end in a clear message and a valid state, never a
  hang or a wrong state.
- **H-NFR-4 Secure.** No secrets in source, profiles, snapshots, logs, events or error messages. Paths from the
  user are checked; listing stays inside the workspace unless the user browses elsewhere.
- **H-NFR-5 Compatible.** The harness declares the Windows, Python, protocol and sequence-format versions it
  supports, and the service reports the workspace, framework and format versions in `tests.list` /
  `session.info`; a mismatch is shown at start-up. Private framework APIs are used only in the service, behind a
  check.
- **H-NFR-6 Usable.** Clear labels, validation shown next to the field, everything reachable by keyboard, errors
  copyable, and no state shown by colour or icon alone.

## 11. Acceptance criteria

1. The harness starts and runs against the fake station over TCP with no hardware libraries installed.
2. The architecture test passes: layering (H-ARCH-2), no import of `sibench_ui` (H-ARCH-1), and no XML code for
   sequences or instances outside the shared library (H-ARCH-5).
3. Invalid configurations, profiles, instances and sequences are refused with a message per field or path, and no
   file is left half-written.
4. The shared library:
   - every file it writes validates against the XSD;
   - the framework repository's sample sequences read and write back unchanged;
   - its `env-preset` reading agrees with the runner's parser;
   - its expansion gives the runner's order for every strategy;
   - migration has tests;
   - only one copy of the XSD exists (or the copies are checked identical).
5. Against the fake station: every row of section 8, refusal of commands in the wrong state, abort, sequence stop
   on first failure, runner crash and recovery, and cleanup after a failure, each covered by a test.
6. A long fake test leaves the window responsive, the console bounded, and the complete log on disk.
7. Tests show no secret in profiles, logs, exports or error replies.
8. The new methods are in `station_protocol`, the generated reference and JSON Schema, and the conformance suite.
9. On a real bench: one-shot run, session open, run an instance and a sequence made with the Sequence Editor,
   snapshot, SiBench launch, disconnect, close and reopen, with the software, workspace and format versions
   recorded.
10. The release notes state the supported environment, known limits, what to do after a runner crash, and how to
    shut down safely.

## 12. Open questions

**Q-1 Test isolation in the service.** Test code needs the position's `dut` object, and the station also serves
`registers.*` etc. on that position. Does a session run its tests in a worker process that owns the position's DUT
connection while the session is open (and the service routes calls for that position to it)? Or another design?
For the station owner.

**Q-2 Workspace markers.** Which files or folders make a valid "RF six" workspace, where test types live, and
where the instance folders (`release_dir`s) are.

**Q-3 Instance file format.** Seen in two samples (appendix B). Still open: is there a schema for it
(`test_schema_rev_major/minor` suggests one); can a file hold more than one `TEST`; which sections exist besides
`TEST_PROPERTIES`, `MEAS_SETTINGS`, `RADIO` and `HW_CONFIG`; what `meas_method`, `meas_class`, `release_num` and the
`InputXml.xslt` stylesheet are for; how a sequence's `TestType` relates to the instance's `test_class` (the sample
sequence says `FrameworkTest`); and how `RADIO`/`PHY` relates to the sequence's `PHYName` and `HW_CONFIG` to the
session's hardware settings (H-CFG-1).

**Q-4 Instruments.** Which instrument roles exist; what "reset" does and whether it may run while another tool
uses the instrument; whether a session should `claim` the instruments it uses.

**Q-5 Station config per session.** The script accepts a custom station configuration file. The station service
is set up from one configuration for every tool; may a session use another one, and what happens to other clients
if it does?

**Q-6 Hardware values.** The allowed values of RF port, HFXO mode, DC-DC mode, and the ranges of HFXO frequency
and CTUNE code (the customer draft types them as free text).

**Q-7 Credential store.** Does the station service run as the same Windows user as the GUI, so both see the same
credential store? If not, where does the credential go?

**Q-8 Override types.** For file-based instances the type is the instance `prop`'s .NET type name (L-2). Still
open: the full list of type names in use and how each is written (lists as `[2440e6]`; booleans as `True`;
``System.Collections.Generic.Dictionary[System.String,System.Object]`` seen with an empty value); what
an empty value (`value=""`) means (empty list, or "not set"); and, for instances whose inputs are a Python class
(`class_definition`, `test_inputs_module`), how the station lists those inputs and their types so the GUI can offer
them.

**Q-9 Simulation policies.** The customer draft has `simulation_policy: "normal"` and is cut off there. Which
policies exist, how the service knows a DUT is simulated, and which instances get substituted by what.

**Q-10 Limits.** Per-step cleanup time limits; how long an unstarted plan is kept; how long the service keeps
run records (`activity.result`); console line limit; log file sizes and retention.

**Q-11 Package name.** *Settled 2026-12-12:* `debug_harness`, launched as `debug-harness`. The `sys.hello`
client name is set with the protocol 3 client.

**Q-12 GUI crash with a session open.** Leave the session open for the GUI to pick up after restart (as DUT
connections survive a client disconnect today), or close it when its client has been gone for some time?

**Q-13 Reloading modules.** Reload the reload folders automatically before every run, or only when the user asks?

**Q-14 Pages.** Is the page split in section 9.3 right: the prototype's five tabs as Setup, Tests, Sequences, Run
and Diagnostics, plus Settings, with the console in the bottom dock?

**Q-15 Conditions.** The parser's rules are now known (appendix B). Still open:
- which channel names are allowed: the station's power roles, or any name;
- whether `soak-time-min` and the `presets` / `active-preset` document are used anywhere (the runner we saw reads
  neither) or can be dropped from the schema;
- a negative soak is documented as "don't set the temperature", but that code is commented out; is that meaning
  wanted?
- which positions or profiles apply a condition's rails to the supplies, and which only record them (the MCU
  harness's voltage calls are commented out; the characterization proposal says tests control voltage). The
  station needs this as a setting per position.

**Q-16 Splits.** What a split (A–F) is, how a sequence selects splits now that `IncludeSplitList` /
`ExcludeSplitList` are deprecated ("use include/exclude": which key?), what the `env-preset` table's `Split_Enable`
column holds and does, and what a split means for a harness session on one DUT position.

**Q-17 Running with no instance.** Can a test class run with its own defaults and no instance file? The
`AnaValADCDynamicTest` sample suggests the existing answer is a thin instance file that points at the test's Python
inputs class. The characterization proposal has a `defaults` input mode for the same thing. Which one, and how is it
written in a `TestInstance`?

**Q-18 Several DUTs in one file.** An `ArrayOfTestSequence` holds one `TestSequence` per `DUT_Position`, and the
runner orders them together (L-6). A harness session is on one position. When the file has several sequences, does
the session run only the one for its position, refuse the file, or can a session span positions (several DUTs in one
chamber)? If the position differs from the session's, does the session's win?

**Q-19 Action blocks and limits.** What action blocks (`ActionBlockInstance`, `action_block_dir`) and `Limit` /
`limit_file` do at run time. The harness keeps and shows them; does it need to edit them in v1?

**Q-20 Format versions.** The XSD says `version="1.2"`; files carry a `version` attribute defaulting to `1.0.0`
and samples leave it out. Which number is the format version a file declares, and what changed between versions?

**Q-21 The library's home and owner.** Name (proposed `test_sequence`); whether it lives with `labate` (owned by
the framework team) and whether the framework's runner uses it to read sequences; while that's settled, it is
built in this repository like `station_protocol`, importing no tool. Which XSD validator it may depend on
(`lxml` or `xmlschema`). Whether `TsXMLModel` already contains a model to start from.
*Partly settled 2026-12-13:* it is `src/test_sequence/` in this repository, and its XSD validator is `lxml`. Whether
it moves to `labate`, and whether the runner uses it, are still the framework team's call. Its copies of the two XSDs
were typed from photos of `labate/input_models` (both of the framework's sample sequences validate against them); L-1's
test that they are identical to the originals waits until the library can read `labate`.

**Q-22 The characterization proposal.** Will its owners (the Sequence Editor / characterization harness side)
agree that its models become the Station API's `tests` methods (section 3.2), with the Sequence Editor as a Station
API client, so that one backend serves every UI and there is no second HTTP service? Do characterization runs need
several DUT positions in one run (Q-18), which the Debug Harness doesn't? Does the Python runner API it
maps to (`DirectRunRequest`, `SequenceRunRequest`, `PlanBuilder`, `Runner`) exist or is it planned? If so, the
station service should call it rather than build its own plan and run loop. Do clients need paged result records and
artifact download, or are the results database and output folder enough?

**Q-23 SiBench's theme in the harness.** *Settled 2026-12-12:* a small shared package, `bench_kit`, that both
apps use (H-ARCH-1): one implementation per concept instead of copies that drift. Its boundary (2026-12-12):
generic pieces stay in the kit (including `TimePlot`, `Sparkline`, `SegmentedControl`, `CardHeader`, `HelpTip`,
`AppMenu`); SiBench-only widgets and tokens live in SiBench's `SiBench.Widgets` QML module.

**Q-24 Sequence files with their own conditions.** A Debug Harness run always uses the configuration's one
condition (H-CFG-1, H-RUN-3). When the harness opens a sequence whose file has its own `env-preset` or `Include` / `Exclude`
(for example one the characterization harness wrote), is ignoring them for the run, with a note, right? Or should
such a file be refused?

**Q-25 Overrides in the GUI.** The customer's requirements allow typed input overrides per test (REQ-SCRIPT-03), but
their GUI has none: the user edits the instance XML. Does v1 edit only the XML, as the prototype does, or also
offer overrides (H-RUN-4) without changing the file?

**Q-26 What the runner does with Include, Exclude and the order.** *Settled 2026-12-13* from the runner's
`sequence_utils.py` (appendix B): Exclude stops an instance by `Temperature` only; Include, `UseExcludeList` and the
deprecated lists aren't applied; a group without `TestGroupSelected` doesn't run; and the four strategies order the
positions as appendix B says. The library does the same, and warns where a file says something the runner ignores.
Whether the runner *should* apply Include and the other Exclude keys is the framework team's call (5.4).

---

## Appendix A. Where each customer requirement went

| Customer | Here | Change |
|---|---|---|
| Purpose, product goal, users, scope | 1 | |
| ARCH-01 layers | H-ARCH-2 | SiBench's layers |
| ARCH-02 dependency direction | H-ARCH-1, 2; section 2 | |
| ARCH-03 execution isolation | H-RUN-9, Q-1; section 3 | isolation in the station service |
| ARCH-04 no shared mutable state | H-ARCH-4 | JSON over the Station API |
| ARCH-05 testable adapters | H-ARCH-3 | fake station over TCP |
| CFG-01 workspace | H-WS-1, Q-2 | workspace is the station's |
| CFG-02 settings | H-CFG-1 | the temperature loop becomes one temperature and soak: one condition per run |
| CFG-03 validation | H-CFG-2, L-4 | adds `session.check` and the library's check |
| CFG-04 profiles, secrets | H-CFG-4, H-CFG-5 | |
| CFG-05 autosave | H-CFG-3 | |
| CFG-06 last selection | H-CFG-6 | |
| SEL-01 test discovery | H-WS-2, H-WS-4 | `tests.list` in the service |
| SEL-02 instance discovery | H-WS-2, H-WS-3 | instances from the `release_dir`s |
| XML-01 view/edit/validate/atomic | H-XML-1 – 3, L-3, L-4 | checked by the library |
| XML-02 external changes | H-XML-4 | |
| SEQ-01 sequences | H-SEQ-1, H-SEQ-2 | the framework's `TestSequence` format |
| SEQ-02 validate, save first, stop on failure | H-SEQ-3, H-SEQ-4, H-XML-5 | |
| SCRIPT-01 settings form | H-CFG-1 | |
| SCRIPT-02 power rails, position check | H-CFG-1, H-RUN-2, H-RUN-3a | the condition's rails are the power settings |
| SCRIPT-03 invocations | H-RUN-3, H-RUN-4, Q-8, Q-17 | instances and `TestInstanceOverrides` |
| SCRIPT-04 temperature loop | H-RUN-3, H-RUN-3a | not taken: one temperature per run; sweeps are the characterization harness's; `instruments.chamber.*` semantics |
| SCRIPT-05 simulation, effective plan | H-RUN-5, Q-9 | |
| SCRIPT-06 database streaming | H-RUN-2, H-OUT-2 | |
| SCRIPT-07 cleanup | H-RUN-7 | releases only what the session set up |
| SCRIPT-08 lifecycle choice | H-RUN-1, H-RUN-13 | |
| RUN-01 states | H-RUN-1, section 8 | derived from facts |
| RUN-02 init order | H-RUN-2 | reuses an existing DUT connection |
| RUN-03 run a test, structured result | H-RUN-3, H-OUT-1 | |
| RUN-04 one operation at a time | H-RUN-8 | position activity + locks |
| RUN-05 output, events, logs | H-OUT-3, H-OUT-4 | |
| RUN-06 failure detail | H-OUT-1, H-OUT-2 | |
| RUN-07 cancellation | H-RUN-10 | `activity.abort` |
| RUN-08 shutdown order | H-RUN-7 | |
| INFO-01 snapshot | H-DIAG-1 | |
| INFO-02 redaction, export | H-DIAG-2 | |
| MOD-01 imported modules | H-DIAG-3, Q-13 | |
| FW-01 firmware | H-DIAG-4 | |
| EXT-01 SiRAT launch | H-EXT-1 | SiRAT is now SiBench |
| EXT-02 DUT disconnect | H-EXT-2 | reason kept in the GUI's log |
| NFR-01 – 08 | H-NFR-1 – 6, H-OUT-4, H-ARCH-4 | |
| Acceptance criteria 1 – 8 | 11 | adds the library's criteria |
| API contract: types, methods, matrix, errors | 7, 8 | Station API conventions; `TestSequence` and the resolved `Plan` replace `ExecutionPlan` |

## Appendix B. The formats as they are today

From photos of the framework repository (`labate`, 2026-12-12): `input_models/TestSequenceLibrary.xsd`
(version 1.2), `env_preset.xsd`, the sequences `test_sequence_1.xml` and `sequence_library_coverage.xml`, and the
instance files `T.TxLpwCtuneTest.01.LPW.0001.0001.2400.0003.xml` and
`T.AnaValADCDynamicTest.01.everest.0000.0000.0000.0000.xml`. The library (section 5) is built from the real
files, not from this summary.

**Sequence (`ArrayOfTestSequence`).**

```
ArrayOfTestSequence  @version? (default "1.0.0")  @FolderID?
└─ TestSequence+
   ├─ TestSequenceName, DUT_Position (int), DUT_enabled (bool)
   ├─ TestGroup+  ── TestGroupName, TestGroupSelected?, TestInstanceList
   │                 └─ TestInstance+  (any order)
   │                    TestInstanceGroupName, TestInstanceName, TestType, TestTypeGUID?, TestSelected,
   │                    Description, TestTime_secs? / _mins? / _hours?, UseExcludeList? (default true),
   │                    Include? / Exclude?   JSON list of rows, e.g. [{"Temperature":-20}] or
   │                                          [{"Temperature":32, "VDD_IO":3.3}]
   │                    TestInstanceOverrides?  prop @name="SECTION.name" @value="text"
   │                    PHYName?, ActionBlockInstanceList?
   │                    deprecated: Include/Exclude Voltage/Temperature/SplitList
   ├─ Conditions  ── env-preset (EnvironmentPreset), release_dir, action_block_dir?
   ├─ Limit?  ── limit_file
   └─ DUT_type?, Comments?
ActionBlockInstance: ActionBlockGroupName, ActionBlockInstanceName, Description?, ActionBlockType,
                     RetryCount? (int, 0), HaltTesting? (bool, false)
```

**Conditions (`env_preset.xsd`).** `EnvironmentPreset` is a string with attributes `name` (required) and
`soak-time-min`. A separate root `presets` holds several `env-preset`s and an `active-preset` attribute. The
string is a table: a header line, then one row per condition, comma-separated:

```
<env-preset name="TODO_PSV">Temperature,Soak Time,VDD_DIG,VDD_VREG,VDD_IO,VDD_PA,VDD_RF,VDD_ANA,VDD_DEC
25,0.1,3,1.8@0.04,3,3,3,3,0
85,0.1,3,1.8@0.04,3,3,3,3,0</env-preset>
```

Columns vary per file (one sample has only `Temperature,Soak Time,VDD_IO`).

How the runner reads it (`labate/utils/env_preset.py`, `EnvPresetEntry.construct_presets_from_string`):
- **Parsing:** the text is stripped and read as CSV with a header row. Each row becomes one condition, and
  duplicate rows stay separate.
- **First two columns:** the first column is the temperature and the second the soak time, both as floats,
  whatever their headers are called. The soak is in minutes (`set_temperature_mcu` multiplies it by 60 and logs it
  as minutes).
- **Other columns:**
  - a column named `Split_Enable` sets the row's split enable, kept as text;
  - every other column is a channel named by its header;
  - a cell is `voltage` or `voltage@current` (`VOLT_CURRENT_DELIM = "@"`), and the current is also used as the
    current range;
  - an empty cell means the row has no value for that channel;
  - voltage and current are kept as text.
- **Rows with no channel** are an error, or skipped with a warning when the caller asks for warnings. A direct run
  in the characterization proposal may have none if the profile allows.
- **The `soak-time-min` attribute** isn't read.

How a condition is applied (`harness_utils/test_utils.py`, `set_temperature_mcu`):
- with a simulated chamber, the soak is set to 0;
- if the temperature equals the previous setpoint, the chamber isn't set again and there's no new soak;
- otherwise `SetTemperatureAndSoak(temperature, tolerance_c, soak_min, timeout_min, callback)` runs;
- the documented "negative soak skips setting" and "don't re-soak if already there" logic is commented out;
- in the MCU harness the preset's voltages are recorded in the session but not applied to the supplies. This comes
  from a code summary that says the calls are commented out in `harness/base.py`; we haven't seen that code
  ourselves.

How sequences are loaded and ordered:
- **Loading** (`harness_utils/config_utils.py`, `load_test_sequences`): either the one `sequence_file` the station
  config names, or every `*.xml` under `sequence_files_dir`, all merged into one `ArrayOfTestSequence`. A file that
  doesn't parse is skipped without a message.
- **Ordering** (`harness_utils/sequence_utils.py`, `build_test_order`): the sequences are ordered with a
  `TestOrderStrategy`, `MINIMIZE_NOTHING` by default. The harness config (`harness_config_mcu.xml`) selects the
  file and the strategy. Every position's table takes part, enabled or not; disabled positions are skipped when the
  steps are produced.
  - `MINIMIZE_NOTHING`: each position's conditions in table order, position after position.
  - `MINIMIZE_STATES_ASCENDING` / `_DESCENDING`: each temperature once, sorted; at each, position after position,
    all of that position's rows at that temperature in table order.
  - `MINIMIZE_NUMBER_TRANSITIONS`: consecutive repeats of a temperature are merged per position; the positions'
    temperature orders are merged into one graph, reusing a temperature's node wherever that makes no cycle, and
    walked breadth first, each node after all its parents. This is tried with each position first, keeping the
    shortest result (the first on a tie). At each temperature, each position runs its next run of rows at it. Where
    two nodes could come next, the runner's choice depends on the order of a Python set of objects.
- **Steps** (`TestOrder.iteritems`): under each condition, for an enabled position, the instances of each group
  whose `TestGroupSelected` is true, in file order, that are selected, not excluded, and not skipped at run time
  (an action block that failed in the group). An instance is excluded when a row of its `Exclude` (read with
  `eval`) has a `Temperature` equal to the condition's; other keys are ignored. `Include`, `UseExcludeList` and the
  deprecated lists aren't read.
- **Running** (the harness `conftest.py`): the order becomes pytest cases. The test class is taken from
  `TestInstanceName.split(".")[1]`, and each test module's `verify_hardware_setup` is checked before the run.

**Test instance file.** One file per instance, named after it, in a `release_dir`:

```
<?xml-stylesheet type='text/xsl' href='InputXml.xslt'?>
<Root><TESTS>
  <TEST test_id="(GUID)" test_name="T.TxLpwCtuneTest.01.LPW.0001.0001.2400.0003" dut_name="LPW"
        test_class="TxLpwCtuneTest" test_default_name="…" test_inst_description="…" test_inst_comments="…"
        meas_method="1" meas_class="TxSpectrumMeasurement" release_num="1279"
        test_schema_rev_major="1" test_schema_rev_minor="0">
    <TEST_PROPERTIES> <prop name="DUT_Frequency_Hz" type="System.Collections.Generic.List`1[System.Double]"
                            value="[2440e6]"/> … </TEST_PROPERTIES>
    <MEAS_SETTINGS>   <prop name="SA_Span_Hz" type="System.Double" value="1e6"/>
                      <prop name="SA_AutoLevelEnable" type="System.Boolean" value="True"/>
                      <prop name="SA_AvgCount" type="System.Int32" value="10"/> … </MEAS_SETTINGS>
    <RADIO>           <prop name="PHY" type="System.String" value="PHY_Internal_2450M_CW_BW2520KHz_0K"/> </RADIO>
    <HW_CONFIG>       <prop name="PA_Mode" type="System.String" value="PA_MODE_LP"/> </HW_CONFIG>
  </TEST>
</TESTS></Root>
```

The name follows `T.<test_class>.<NN>.<dut_name>.<four 4-digit fields>`. A second style keeps the inputs in
Python: its `TEST_PROPERTIES` hold only `class_definition`, `test_input_instance` (a class name) and
`test_inputs_module` (e.g. `everest_val`). A sequence override `TEST_PROPERTIES.supply_voltage_list` names a
`prop` in a section of the instance file.
