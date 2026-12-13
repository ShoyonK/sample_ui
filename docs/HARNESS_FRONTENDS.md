# Harness front ends on the shared backend

**Status:** draft for review, 2026-12-12. A proposal: nothing here is agreed until the user, and the owners of the
characterization harness and of the framework (`labate`), have reviewed it. **F-Q-n** points to an open question in
section 7. The Debug Harness's own requirements are in
[debug_harness/REQUIREMENTS.md](debug_harness/REQUIREMENTS.md) (H-*, L-*, Q-*).

## 1. The two tools

| | **Debug Harness** | **Characterization harness** (the "Sequence Editor") |
|---|---|---|
| Who | A validation engineer debugging tests at a bench | An engineer planning and running RF / MCU validation characterization |
| Main job | Run one instance or a short sequence many times; edit instance XML; watch the bench | Plan which tests run at which conditions and splits; produce the sequence; run it across temperatures, often for hours |
| Today | Customer prototype (not ours to ship); our requirements in `docs/debug_harness/` | `sequence-editor` repository: PyQt5 + QML, one screen, model in `model.py` |

Both produce the same thing, a `TestSequence` in the framework's XML format, and both run it through the station
(REQUIREMENTS.md 3.2).

## 2. What is shared, and what isn't

**Shared: the backend.** Everything that decides what runs on the bench is implemented once:

| Shared code | Does | Used by |
|---|---|---|
| `test_sequence` library (REQUIREMENTS.md section 5) | Reads, checks and writes the sequence and instance XML; parses `env-preset` (soak units, `V@A` cells) and typed `prop` values; expands a sequence into the runner's order | station service, both front ends, the framework's runner if its owner agrees |
| Station API, `tests` methods (REQUIREMENTS.md section 7) | Lists tests and instances, resolves a sequence into a plan, runs it, reports progress and results | both front ends, through `station_client` |
| `station_protocol`, `station_client` | Wire types and the client connection | every station GUI |

**Not shared: the front ends.** Each tool has its own package, QML, ViewModels and pages, designed for its own
users, released on its own schedule. No front-end package is shared between them, and neither imports the other.
(The Debug Harness does share plumbing and the theme with SiBench, the other station GUI in its repository,
through `bench_kit`: REQUIREMENTS.md Q-23. That is not shared with the Sequence Editor.)

Why: the two tools serve different jobs (a planning grid used for hours against a quick edit, run, inspect loop), so a
shared widget would grow options for both and couple their releases; and the Debug Harness is a customer deliverable
while the characterization harness lives in another repository. Duplicated UI code is cheap and fails visibly.
Duplicated backend logic fails silently, as a wrong run. So the line is drawn where correctness lives.

A shared front-end package is made only when there is real duplication that hurts: a third GUI needing the same
thing, or copies drifting in a way users notice. Not in advance.

## 3. Rules for both front ends

- **F-1 One document.** A sequence is the framework's `ArrayOfTestSequence` XML, read, checked and written only
  through `test_sequence`. Neither tool has its own XML code, and neither writes tags the schema doesn't allow.
  Planning that the XML can't express is in section 5.5.
- **F-2 One backend, one API.** Both reach the backend only through the harness API
  ([HARNESS_API.md](HARNESS_API.md)): `tests.list`, `tests.inputs`, `tests.resolve` → plan, `tests.run` /
  `tests.run_once`, activities and events, over `station_client`. Inside each front end that API sits behind one
  gateway interface, so the UI can change without touching the backend and the backend without touching the UI.
  Neither front end runs tests itself.
- **F-3 The UI never recomputes what affects a run.** Unit conversions, parsing, expansion, plan order, and the
  text of problems come from the library or the station, and the UI shows them as they are. So the two tools show
  the same numbers, the same plan and the same messages without sharing UI code.
- **F-4 Same words.** Both tools use the vocabulary in section 4, in labels, messages and code, because the data
  underneath is the same.
- **F-5 Library runtime.** `test_sequence` supports Python 3.10 (the product's version) and later, so either tool can
  use it on its own runtime.

How each tool is built inside (layering, widgets, look) is that tool's own decision. The Debug Harness follows
SiBench's pattern (REQUIREMENTS.md H-ARCH-2).

## 4. Shared vocabulary

| Word in the UI | In the XML | Notes |
|---|---|---|
| **Sequence** | `ArrayOfTestSequence` file | One file can hold one `TestSequence` per DUT position (REQUIREMENTS.md Q-18). |
| **DUT sequence** | `TestSequence` | Its DUT position, enabled flag, groups and conditions. |
| **Group** | `TestGroup` | Selected or not. |
| **Instance** | `TestInstance` + its instance file in `release_dir` | Named by `TestInstanceName` (`T.<class>.…`). Shown with its test class and description. |
| **Test** | the instance's `test_class` | The Sequence Editor's "test" is an instance today (5.6). |
| **Tag** | `TestInstanceGroupName` | The Sequence Editor writes its tag here today (F-Q-2). |
| **Condition** | one `env-preset` row | Temperature, soak, rails. The name is a label only (5.2). |
| **Rail** | an `env-preset` channel column | Voltage, optional current limit (`V@A`). |
| **Soak** | the `env-preset`'s second column | In minutes, in the file and in both UIs (5.2). |
| **Split** | `Split_Enable` column / deprecated split lists | Meaning still open (REQUIREMENTS.md Q-16). |
| **Runs at** | `Include` / `Exclude` | Which conditions an instance runs at. |
| **Setting** (override) | `TestInstanceOverrides` `prop` | `SECTION.name`, typed by the instance file. |
| **Plan** | the result of `tests.resolve` | Steps, order strategy, exclusions, issues. |
| **Step** | one plan step | DUT position × condition × instance. |
| **Issue** | an `Issue` with a path | One format for the library's checks and the station's. |

## 5. How the characterization harness's concepts map to the XML

The Sequence Editor today keeps a YAML source and generates XML from it with string joins. Its planning concepts
(tags, rules, sweeps, per-cell settings) have no place in the XML. To share one document (F-1), this is the mapping.

### 5.1 Coverage is the XML

The coverage matrix, instances × conditions with run or skip per cell, says exactly what the XML's `Include` /
`Exclude` plus the library's expansion (L-6) say. So:
- **Opening any sequence XML** (one made by the Debug Harness, by hand, or by an older tool) shows its coverage
  matrix, read through the library. No other file is needed.
- **Rules and tags are a way to fill the matrix**: "tests tagged *rx* run at every condition below 0 °C on splits
  A–C". Applying a rule writes `Include` / `Exclude`. A cell clicked by hand is a manual `Include` / `Exclude`.
- **Saving writes the XML**, which is what runs. The rules that produced it are kept in a planning sidecar (5.5), so
  editing later re-applies them. If a file is opened without its sidecar, the matrix is there and the rules aren't.

### 5.2 Conditions

- A condition is one `env-preset` row. Temperature is the first column and soak the second; every rail is a column.
- **Soak is in minutes** in the file: the runner multiplies it by 60. Today's Sequence Editor keeps soak in seconds
  and writes the number unchanged, so a 60 s soak runs as 60 minutes. It should show and store minutes, as the runner
  and the characterization API proposal do; only the Station API wire uses `soak_s`, converted by the library.
- **Rails left blank use the sequence default** in the Sequence Editor. In the file, an empty cell means "no value
  for that rail". So the editor writes the default into each cell, and the file stays the truth.
- **Condition names** (`hot`, `85C_2`) aren't in the XML. Conditions are identified by their values (`Include` /
  `Exclude` match `{"Temperature": -20}`), so names are display labels: generated from the temperature, or kept in
  the sidecar.
- A rail cell may carry a current limit (`V@A`), which the Sequence Editor can't show or keep today; reading through
  the library keeps it.

### 5.3 Sweeps

A sweep generates ordinary condition rows. The XML holds the rows; the sweep (start, end, step, prefix) lives in the
sidecar so it can be edited as one unit. Without the sidecar, the rows are plain conditions.

### 5.4 Per-cell settings

The XML has no per-condition overrides. Until it does (REQUIREMENTS.md 5.4), cells of one instance with the same
settings are written as **one `TestInstance` per settings group**, each with its own `Include` and
`TestInstanceOverrides` (REQUIREMENTS.md 5.3). On reading, instances with the same name that differ only in settings
and `Include` are shown as one row with per-cell settings again. Property types and defaults come from the instance
file through the library, not from `sample_props()`.

### 5.5 What the sidecar holds

Only planning that the XML can't express: rules, sweep definitions, condition labels, and the matrix's view state.
It's a small versioned JSON file next to the XML (`<name>.plan.json`), written with it. The XML never depends on it.
YAML as the source of truth goes away (F-Q-1).

### 5.6 What else changes in the Sequence Editor

These come from comparing its `to_xml()` with the schema and the runner:
- `release_dir` (required by the schema) is never written, so its files don't validate.
- `<Conditions>`, `<Splits>` and `<ConditionSettings>` inside `TestInstance` aren't in the schema, and the runner
  ignores them.
- Its run plan orders temperatures its own way (25 °C first, then hot, then cold). The runner orders by strategy
  (L-6). The editor shows the station's plan from `tests.resolve` (F-3).
- Its "test" is a free name. It becomes an instance from the workspace, with its file, class and property types.
- Its own validation messages for the document are replaced by the library's issues (F-3). Checks that are only
  about planning (a rule matching no tag) stay its own.

## 6. Requirements on the characterization harness front end

Its current behaviour, kept, restated on the shared backend. None of this adds features. Its UI design stays its
own.

- **C-1** Tests are instances from the workspace (`tests.list`, or read locally through the library: F-Q-3), each
  with a tag; removing one removes its row.
- **C-2** Conditions are added, edited, removed and sorted by temperature; a name is optional (generated from the
  temperature).
- **C-3** Temperature sweeps: start, end, step (both ends included), shared overrides, optional prefix; one card;
  edit regenerates, keeping per-temperature rules, cell overrides and settings for temperatures still in it;
  remove and ungroup.
- **C-4** Rules assign a tag or a test to conditions (or "all", or a whole sweep) and splits; edit and remove.
- **C-5** Defaults: soak and each rail, edited in place; the DUT position is the `TestSequence`'s.
- **C-6** The coverage matrix: a cell overrides its rule and toggles back; split letters toggle; search by test,
  tag, condition name, temperature or range (`-30..0`, `>50`); pinned headers; scrolls both ways.
- **C-7** Per-cell settings: multi-select (Ctrl, Shift), "Apply to" selected cells or selected tests at every
  condition, changed values marked with reset, "mixed" across a selection, a mark on cells with settings. Fields
  are typed by the instance file.
- **C-8** Save writes the XML (through the library) and the sidecar; Open reads an XML with or without its sidecar
  (5.1); a YAML file from the current tool is imported once.
- **C-9** Excel export and import in the current horizontal layout.
- **C-10** Live validation; Save is blocked on errors, and the list opens to show why. Document problems come from
  the library (F-3).
- **C-11** The run plan is the station's plan (`tests.resolve`), with the duration estimate kept and labelled as an
  estimate.
- **C-12** Runs go through the station (F-2), with `stop_on_failure: false` (characterization finishes a plan
  through failures).
- **C-13** Builds as a single-file Windows executable as today, with its start-up self-check.

## 7. Open questions

**F-Q-1 Source of truth.** Is it acceptable that the XML becomes the characterization harness's document, with
rules and sweeps in a sidecar, replacing YAML? The alternative is proposing rules and sweeps for the XML format
itself (REQUIREMENTS.md 5.4).

**F-Q-2 Tags.** Is `TestInstanceGroupName` the right home for a tag, or does it mean something else to the runner?

**F-Q-3 Planning without a station.** Characterization planning may happen away from the bench. May the editor list
the workspace's instance files locally through the library when no station is connected (the station uses the same
library, so the result is the same)?

**F-Q-4 Characterization setup.** What a characterization run needs beyond the plan: which station and positions,
a profile, results database.

**F-Q-5 Who changes the Sequence Editor,** and where: in its own repository, depending on the released
`test_sequence` library and `station_client`?
