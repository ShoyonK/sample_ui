# Harness API — design spec

**Status:** draft for review, 2026-12-12, updated 2026-12-14. Nothing here is agreed until the station owner, the
Debug Harness's customer, the characterization harness's owners and the framework (`labate`) owner have reviewed
it. Once agreed, it moves into [STATION_API.md](STATION_API.md) and `station_protocol`, and this file goes away.
**A-n** points to an open item in section 13.

## 0. What this is

The one API between a harness UI and the backend that runs tests. Every UI that runs tests uses it, and none uses
anything else to reach the backend:
- the **Debug Harness**;
- the **characterization harness** (the Sequence Editor);
- **SiBench's Tests page**;
- any later UI.

It merges three designs into one:

| Source | For | What it brought |
|---|---|---|
| Customer's "Dense Typed API Contract" | Debug Harness | Sessions (set up once, run many times), the set-up order, cleanup of only what a session set up, live test output, diagnostics, firmware checks, error categories |
| "Characterization UI API contract" (characterization repository, proposal) | Characterization harness | A plan you preview and then run by its id, at-most-once starts, typed conditions, order strategies, exclusions as diagnostics, run and step outcomes, crash = interrupted, ids instead of paths |
| Station API `tests` group (protocol 2, "frontend proposal, not agreed") | SiBench | Discovery and runs as an activity on a position |

It replaces all three. It settles [STATION_API.md](STATION_API.md) open items 2, 7 and 8. The requirements behind
it are in [debug_harness/REQUIREMENTS.md](debug_harness/REQUIREMENTS.md) (H-*, L-*), and how the front ends use it is
in [HARNESS_FRONTENDS.md](HARNESS_FRONTENDS.md).

## 1. Principles

- **The UI chooses, the backend decides and runs.** The UI picks instances, conditions, a sequence and settings. The
  backend checks them, expands them into a plan, owns the hardware, runs test code and records results. The UI
  never imports test classes, loads DLLs, drives instruments or runs the condition and test loops.
- **One owner of the bench.** The backend is the station service, which already owns every DUT and instrument. There
  is no second runner process or second service. Other tools (SiBench) keep working on other positions during a run.
- **What you preview is what runs.** A plan is built and pinned once (`tests.resolve`) and started by its id. Nothing
  the UI does afterwards changes it.
- **One document format.** Sequences cross the wire as the `test_sequence` library's model (the framework's
  `ArrayOfTestSequence`, as JSON), with the same fields and checks as on disk.
- **The UI never recomputes what affects a run.** Units, parsing, expansion, order and problem text come from here.
- **Station API rules apply throughout:** JSON-RPC 2.0 over TCP, `sys.hello` / `sys.subscribe` / `sys.status`, facts
  and requires, activities and events, `data.reason` errors, and the encoding conventions (STATION_API sections 2–7,
  9, 10). This spec only adds to them.

## 2. Concepts

| Concept | Meaning |
|---|---|
| **Workspace** | The station's test code and instance folders (`release_dir`s). |
| **Instance** | A test instance file (`Root/TESTS/TEST`): a test class plus its input values. Named `T.<class>.…`. |
| **Inputs** | An instance's settable properties, each with a section, name, type and default. They come from its file, or from its Python inputs class for instances that point to one. |
| **Sequence** | An `ArrayOfTestSequence`: one `TestSequence` per DUT position, each with groups of instances and its conditions (`env-preset`). |
| **Condition** | One row of a sequence's conditions: temperature, soak, rails, split enable. |
| **Plan** | A resolved sequence: pinned inputs, the ordered steps, exclusions and issues. It has an id, runs at most once and expires. |
| **Step** | One DUT position × condition × instance in a plan. |
| **Run** | Executing a plan, as a station activity. |
| **Session** | A set-up position (power, DUT, instruments, framework session) kept open between runs. Debug Harness only. |
| **One-shot run** | Set up, run a plan, clean up, as one activity. What the legacy script does, and what characterization runs use. |

### Flows

```
Characterization (one-shot):   tests.list ─► tests.inputs ─► [edit sequence locally] ─► tests.resolve(…, config)
                               ─► tests.run_once(plan_id) ─► activity.progress … activity.finished

Debug (session):               session.check ─► session.open ─► activity.finished (session open)
                               ─► { tests.resolve ─► tests.run(plan_id) ─► … activity.finished } ×N
                               ─► session.close ─► activity.finished (cleanup outcomes)

SiBench Tests page:            tests.list ─► tests.resolve(one-instance sequence, …) ─► tests.run_once(plan_id)
```

## 3. Types

Wire shapes in Station API conventions: snake_case, lower-case enums, seconds, Hz, unix-second `ts`, ISO 8601 for
`created` / `expires`.

| Type | Fields |
|---|---|
| `TestSequence` | The `test_sequence` library's model as JSON, with its JSON Schema in the generated reference. Its `env-preset` arrives as typed `Condition` rows, not CSV text. |
| `Condition` | `temperature_c`, `soak_s` (≥ 0), `channels: [{name, voltage_v, current_limit_a \| null}]` (names unique), `split_enable \| null` |
| `InstanceHash` | `name` (`TestInstanceName`), `sha256` of the file the UI has |
| `InstanceSummary` | `name`, `test_class`, `dut_name`, `description`, `path` (on the station, for display), `sha256`, `valid`, `inputs_from` (`file`\|`python`) |
| `Input` | `section` (`TEST_PROPERTIES`\|`MEAS_SETTINGS`\|`RADIO`\|`HW_CONFIG`\|…), `name`, `type` (`float`\|`int`\|`bool`\|`str`\|`float_list`\|…; A-4), `default` (typed JSON value or `null`), `source_type` (the .NET type name as written) |
| `OrderStrategy` | `minimize_nothing`\|`minimize_states_ascending`\|`minimize_states_descending`\|`minimize_number_transitions` |
| `Issue` | `path` (`"sequence.TestSequence[0].TestGroup[1].TestInstanceList[2].Include"`, `"config.rails[1].voltage_v"`), `code` (`excluded`, `unknown_instance`, `hash_mismatch`, `bad_condition`, `bad_override`, …), `message`, `severity` (`error`\|`warning`\|`info`) |
| `Step` | `step_id`, `ordinal`, `pos`, `condition: Condition`, `condition_index`, `group`, `instance`, `test_class`, `sha256`, `overrides: [{name, value}]`, `substituted_by \| null` |
| `Plan` | `plan_id`, `kind` (`session`\|`one_shot`), `session_id \| null` (a session plan's session), `positions: [int]`, `config_files: {station, dut}` (the files the station resolved, `""` in the config being its default; REQUIREMENTS.md H-RUN-5), `order`, `stop_on_failure`, `rails_applied`, `simulated: {dut, chamber}`, `step_count`, `steps: [Step]`, `issues: [Issue]`, `runnable` (no `error` issue), `created`, `expires`, `started_by \| null` (activity id once started) |
| `RunConfig` | One-shot set-up: everything in `SessionConfig` |
| `SessionConfig` | `dut_kind`, `dut_config` (`""` = station default), `station_config` (`""` = default; A-6), `real_serial_number`, `power_up_dut`, `use_power_switch`, `rails: [{name, voltage_v, current_limit_a, enabled}]`, `instrument_roles: [str]`, `reset_instruments`, `calibration`, `chamber: {simulated, tolerance_c, timeout_s, return_to_room, room_c}`, `output_dir`, `results_db: {enabled, queue, credential_name}`, `hardware: {rf_port, hfxo_mode, hfxo_frequency_hz, temperature_compensation, dcdc_mode, ctune_code, ctune_from_hwconfig}`, `reload_dirs: [str]`, `simulation` (A-7) |
| `StepResult` | `step_id`, `status` (`passed`\|`failed`\|`error`\|`skipped`\|`cancelled`\|`interrupted`), `skip_reason \| null`, `started`, `finished`, `failure: {phase, exception_type, message, traceback_ref} \| null` |
| `CleanupStep` | `step` (`save_results`\|`chamber_to_room`\|`disconnect_dut`\|`power_down`\|`stop_chamber`\|`close_results_db`), `ok`, `message` |
| `RunResult` (`activity.finished.result`) | `plan_id`, `outcome` (`succeeded`\|`completed_with_failures`\|`failed`\|`cancelled`\|`interrupted`), `steps: [StepResult]`, `results_db: {attempted, ok, message}`, `cleanup: [CleanupStep]` (one-shot runs), `log_path`, `dropped_output_lines` |
| `SessionFacts` (new key `session` in `PositionFacts`) | `session_id`, `state` (`opening`\|`open`\|`closing`), `client`, `powered_by_session`, `connected_by_session` |

Paths in `SessionConfig` and `InstanceSummary` are paths on the station machine (A-6). The UI never sends Python
class or module names.

## 4. Methods: discovery

| Method | Does | Requires |
|---|---|---|
| `tests.list()` | The workspace: `{workspace: {root, ok, issues}, format_versions: [str], test_classes: [{name, source}], instances: [InstanceSummary], issues: [Issue]}`. Reads instance files through the library; never imports test code. A file it can't read is an issue, and the rest still load. | — |
| `tests.read_instance(name)` | `{name, text, sha256, issues: [Issue]}`: an instance file's text as it is on disk, its SHA-256, and the library's check of it. Unknown name → `not_found`. | — |
| `tests.save_instance(name, text, base_sha256)` | Writes `text` (the file's own line endings kept as sent) only if the file on disk still has `base_sha256`, and returns the file as saved, as `tests.read_instance` does. A file that changed since → `wrong_state` with `missing: ["unchanged_file"]` and the file's `sha256` on disk, so the UI offers reload or overwrite (REQUIREMENTS.md H-XML-4). Text the library can't read as an instance file → `invalid_params`; problems it can read past come back in `issues`, and the file is saved. | — |
| `tests.inputs(instance)` | `{instance, inputs: [Input]}`: what can be overridden and how it's typed. File-based instances: from the file. Python-based: the station imports the inputs class to list them (the one call here that imports test code; A-4). | — |

Instance files live on the station machine, so a UI edits them through these two calls and never on disk itself:
the station's library checks every save, and a file another program changed meanwhile is never overwritten.

## 5. Methods: plans

| Method | Does | Requires |
|---|---|---|
| `tests.resolve(sequence, instance_hashes, order, stop_on_failure, pos?, config?)` | Builds and keeps a `Plan` without touching hardware. With `config` it's a one-shot plan for the positions the sequence names (or `pos`). Without it, a session plan for the open session on `pos`, pinning that session's config and its `session_id`. Returns the `Plan`. | — |
| `tests.plan(plan_id)` | The `Plan` again (after a reconnect). Expired or unknown → `not_found`. | — |

What resolve does, in order:
1. Validate `params` (Station API rules). A sequence that doesn't match the schema → `invalid_params` with
   `data.param` into it.
2. Check the sequence with the library: every problem becomes an `Issue`, all of them, not just the first.
3. Read every instance file the sequence uses once, compare with `instance_hashes` (`hash_mismatch` → error issue),
   and pin the content.
4. Check overrides: each `SECTION.name` exists among the instance's inputs and its value parses as that input's
   type.
5. Expand with the library (L-6) in the chosen `order`. Each step is a selected instance of a selected group at a
   condition whose temperature its `Exclude` doesn't name, as the runner decides it (REQUIREMENTS.md appendix B).
   An exclusion is an `info` issue with code `excluded`, not a step.
6. Apply the simulation policy (substitutions, `simulated`) and the station's rail policy (`rails_applied`; A-5).
7. Check what only the station knows (positions exist, rails exist, instrument roles exist).

**The station decides what runs.** A UI sends the sequence as the user has it, everything included: groups and
instances that aren't selected, overrides, conditions and filters. It never sends a list it worked out itself.
Which instances run, in what order, at which conditions and with which overrides is the station's expansion (step
5, with the shared library), so a sequence runs the same whichever tool sends it, and the plan the UI shows is
exactly what runs. `instance_hashes` lists only the files the UI has read (an instance it shows or just saved);
the others are read here for the first time.

A plan with any `error` issue is returned with `runnable: false` so the UI can show every problem; starting it is
`invalid_params`. Plans expire (`expires`; A-9). Nothing is pinned twice: once resolved, edits in the UI need a new
resolve.

## 6. Methods: runs

| Method | Does | Requires |
|---|---|---|
| `tests.run(plan_id)` | Activity on the plan's position: runs a session plan in the open session (section 8). | `session`, `idle`, `no_fault` |
| `tests.run_once(plan_id)` | Activity: set up with the plan's config (section 8 order), run, clean up (section 8 list). | `no_session`, `idle`, `no_fault` (every position in the plan) |
| `activity.result(activity_id)` | The `activity.finished` data of a finished activity, from the run record (section 7). Running → `wrong_state`; unknown or expired → `not_found`. | — |
| `activity.abort(activity_id)` | As today: cooperative. | — |
| `tests.modules(activity_id)` | `{modules: [{name, source, in_reload_dirs}]}`: what that run's test code imported. | — |

**At most once.** Starting a plan that has already started returns the same `activity_id` and starts nothing. This
makes a retry after a lost connection safe; no idempotency key is needed. A session plan started with `run_once`, a
one-shot plan started with `run`, or an unrunnable plan → `invalid_params`. A session plan whose session has ended
(even if another is open on the position now) → `wrong_state` with the plan's `data.session_id`.

## 7. Run behaviour

- **Steps run in plan order.** A step's condition is applied when it differs from the previous step's:
  - Update the framework session's environment.
  - If the temperature changed: set the chamber, wait within `tolerance_c` (fail after `timeout_s`), then soak
    `soak_s`. If it didn't change: no new set or soak.
  - Simulated chamber: no soak, and progress says no physical change happened.
  - Apply the rails to the supplies only if `rails_applied`.
- **Each step** calls the instance's test with its pinned inputs and overrides, through the framework (A-1 for how
  test code is isolated).
- **Stopping.** With `stop_on_failure` the first `failed` or `error` step stops the run, and the remaining steps are
  `cancelled`. Without it, the plan finishes and the outcome is `completed_with_failures` if any step didn't pass.
  A step the runner skips at run time (split, DUT disabled) is `skipped` with a reason.
- **Abort** (`activity.abort`): no new step starts; the running step ends at its next safe point; cleanup runs; the
  outcome is `cancelled`, and the activity ends with `ok: false, error: aborted`.
- **Outcomes:**
  - `succeeded`: every step passed or was skipped;
  - `completed_with_failures`: the plan finished, but some steps didn't pass;
  - `failed`: the run itself couldn't proceed (set-up, chamber timeout, results database);
  - `cancelled`: aborted;
  - `interrupted`: the test runner or the service died.
- **Crashes.** If test code takes down what runs it, the position's `fault` is set with cause `runner_crashed`, the
  session (if any) ends, and the bench state is treated as unknown. A step that started but didn't finish is
  `interrupted`, never `passed`. If the service itself restarts mid-run, the run is reported `interrupted` on
  restart (`activity.finished` is sent then, as STATION_API section 7 already requires).
- **Run records.** The service keeps each run's record (plan, step results, outcome, cleanup) on disk until it
  expires (A-9), so `activity.result` answers after a reconnect or a restart. Full test output and tracebacks go to
  the run's log file (`log_path`). Results also go to the results database when the config enables it.
- **No automatic retries** of set-up, connection, power or steps.

## 8. Sessions (Debug Harness)

| Method | Does | Requires |
|---|---|---|
| `session.layout(pos, dut_kind, dut_config)` | `{dut_config, rails: [{name, supply_channel, max_voltage_v}]}`: what the DUT config (`""` = the station default) gives for the position, so the UI offers the rails by name and asks only for values (REQUIREMENTS.md 9.3, Setup). `dut_config` in the reply is the file it read, for display. Reads files only. Unknown `dut_kind` → `invalid_params`; no such config → `not_found`. (A-13) | — |
| `session.check(pos, config)` | `{issues: [Issue]}`: the checks only the station can make. No hardware touched. | — |
| `session.open(pos, config)` | Activity: set up, in this order, each step a progress event. The station gives the session a new `session_id`, never reused, shown in `SessionFacts` from `opening` until it ends. | `no_session`, `idle`, `no_fault` |
| `session.close(pos)` | Activity: cleanup. `result.cleanup` has each outcome. | `session`, `idle` |
| `session.info(pos)` | What the service holds: config in use (credential name only), allowlisted DUT values, instrument roles and devices, framework session state, firmware fingerprint. Never queries hardware. | `session` |
| `session.firmware(pos)` | `{platform, version, sha256, changed_files}`; reads files only. | `session` |
| `session.refresh_firmware(pos)` | Activity: reload firmware and bindings, reconnect or reconfigure the DUT as needed. | `session`, `idle` |

**Set-up order** (`session.open`, and the start of `tests.run_once`):
1. check the config;
2. start the results-database streamer if enabled;
3. check instrument roles, reset them and load calibration if asked;
4. resolve config files and check the position;
5. if the DUT isn't connected, apply the rails if asked (remembering that this session powered them) and connect
   (remembering it). An existing connection with the same config is reused and not marked as the session's;
6. open the framework session;
7. apply rails to the environment and the hardware settings;
8. ready.

If a step fails, what was done is undone by the cleanup below.

**Cleanup** (`session.close`, and the end of `tests.run_once`). Each step is tried once even if earlier ones
failed, and each outcome is reported:
1. save and flush results;
2. return the chamber to room temperature (real chamber, `return_to_room`, normal completion only);
3. disconnect the DUT if the session connected it;
4. power down the rails the session powered, and only those;
5. stop chamber activity it started;
6. close the streamer.

A failed cleanup step sets `fault` with cause `cleanup_failed`. Station instruments stay connected: they're the
station's.

## 9. Facts, requires and locks

- `PositionFacts.session: SessionFacts | null`, announced with `status.changed` like every fact. Its `session_id`
  tells a client that comes back after a lost connection whether the session open now is the one it knew: a
  session that closed and reopened meanwhile has another id.
- New tags: `session` (the position has an open session) and `no_session`. They go into the requires table, and
  clients enable buttons from it as they do today.
- New `Fault.cause` values: `runner_crashed`, `cleanup_failed`.
- A run holds its position's lock like any activity, so calls requiring `idle` on that position are `wrong_state`
  meanwhile. Other positions, and SiBench reading registers where allowed, carry on.
- A one-shot plan over several positions (several DUTs in one chamber) holds all of them: each position's
  `activity` fact shows the run, with the same `activity_id` (A-2).
- Which instrument locks a run holds while test code drives the chamber or other instruments is STATION_API open
  item 10, settled there for runs too. Holding the chamber for a whole multi-position run is proposed (A-2).

## 10. Events

- `activity.progress` for a run, with `kind`:
  - `setup` (`message`, set-up step);
  - `condition` (`condition_index`, `condition`, `simulated`);
  - `step_started` (`step_id`);
  - `step_finished` (`step_id`, `result: StepResult`);
  - `cleanup` (`step`).
  `step` / `total` count steps.
- `activity.finished` as today, with `result: RunResult`.
- `log.line` gains optional `activity_id` and `stream` (`stdout`\|`stderr`) for test output, with
  `source: "tests"`. Output lines may be coalesced or dropped under load and are counted in `dropped_output_lines`.
  `status.changed` and `activity.*` are never dropped.
- After an event `seq` gap the client refetches `sys.status`, and `activity.result` for a run it may have missed
  ending.

## 11. Errors

Station API reasons only (STATION_API section 10). How the earlier designs' errors map:

| Customer (Debug) | Characterization (HTTP) | Here |
|---|---|---|
| `INVALID_STATE` | — | `wrong_state` with `missing: [tags]` |
| `VALIDATION_FAILED` | 422 + details | `invalid_params` for a malformed call; otherwise `issues` in the `Plan` or `session.check` |
| `NOT_FOUND` | 404 | `not_found` |
| `BUSY` | 409 `station_busy` | `busy`, or `wrong_state` with `idle` missing during an activity |
| `CONFLICT` | 409 revision conflict | `hash_mismatch` issue from `tests.resolve` (the UI checks its own files on save) |
| — | 409 `idempotency_conflict` | not needed: the plan id is the key |
| `RUNNER_CRASHED` | run `interrupted` | `fault` cause `runner_crashed`; outcome `interrupted` |
| `UNSUPPORTED_VERSION` | — | `sys.hello` protocol mismatch; a sequence format version not in `format_versions` → `invalid_params` on `sequence.version` |
| `TRANSPORT_ERROR` | lost HTTP connection | `station_client` reconnects; the run continues |
| `INTERNAL_ERROR` | 500 | `internal` |

## 12. Compatibility

- This replaces the protocol-2 `tests.list` / `tests.run(pos, test_ids)`, which SiBench's Tests page uses. Changing
  their shapes needs a new protocol number (STATION_API section 3): **protocol 3**, with SiBench's Tests page
  moved at the same time. SiBench runs a single test as a one-instance sequence through `tests.resolve` and
  `tests.run_once`.
- Everything else in protocol 2 is unchanged.
- The `test_sequence` library's version and the station's `format_versions` decide which sequence files a station
  accepts (L-5).

## 13. Open items

1. **A-1 Test isolation.** How the service keeps test code from taking it down, and who owns a session's DUT
   connection while tests run (REQUIREMENTS.md Q-1).
2. **A-2 Several positions in one run.** May a one-shot plan span positions (several DUTs, one chamber), as the
   runner's order strategies assume? Which locks does it hold, and how do events name it (one activity on several
   positions)? Sessions stay one position each.
3. **A-3 The runner API.** The characterization proposal maps to a Python runner API (`DirectRunRequest`,
   `SequenceRunRequest`, `PlanBuilder`, `Runner`). If that exists or is planned, the station should call it for steps
   5–7 of resolve and for runs, instead of building its own.
4. **A-4 Input types.** The full list of .NET type names and their wire types (lists, booleans, and a
   `Dictionary[System.String,System.Object]` seen in a sample); what an empty value means; and how
   the station lists a Python inputs class's inputs without running test code it shouldn't.
5. **A-5 Rails.** Which positions or profiles apply a condition's rails to supplies, and which only record them
   (MCU tests set their own voltages today).
6. **A-6 Paths and profiles.** `SessionConfig` takes station-side paths (DUT config, station config, output folder,
   reload folders). The characterization proposal allows only station-defined profiles. Should configs become
   named profiles held by the station, with the Debug Harness picking one and overriding only some fields?
7. **A-7 Simulation policies.** Which exist and what each substitutes.
8. **A-8 Result records.** Are step results plus the results database and log file enough, or do UIs need paged
   per-step result records and artifact download (as the characterization proposal has)?
9. **A-9 Lifetimes.** How long unstarted plans and run records are kept.
10. **A-10 Sequence files on the station.** UIs send the sequence's content. Is there also a need to run a
    sequence file that only exists on the station by name (a saved, reviewed sequence), as the characterization
    proposal's `sequence_ref` allows?
11. **A-11 The outcome of a run stopped on a failure.** Section 7 defines `completed_with_failures` as "the plan
    finished, but some steps didn't pass" and `failed` as "the run itself couldn't proceed". A run that
    `stop_on_failure` stopped at a failed step fits neither exactly. The fake reports `completed_with_failures`
    (the steps' statuses say which failed and which were cancelled); confirm, or add an outcome for it.
12. **A-12 Editing instance files.** Settled in this draft: UIs read and save instance files through the station
    (`tests.read_instance`, `tests.save_instance`, section 4).
13. **A-13 The DUT layout.** The Debug Harness's Setup page asks the station for the position's rails
    (`session.layout`, section 8) and the station checks the config's rails against it (`bad_rails`). Confirm the
    method, and where `max_voltage_v` comes from (the DUT config's environment map, or a station limit). The
    harness's port has it as `dut_layout` and its fake implements it.
