"""The editor's document: a sequence file in the framework's XML, plus the planning the XML can't hold.

HARNESS_FRONTENDS.md section 5: the XML is the document (F-1), read, checked and written only through the shared
test_sequence library. What it can't express (rules, sweeps, condition names, defaults, manual overrides) is kept
in a small versioned sidecar, `<name>.plan.json`, written with it. The XML never depends on the sidecar:

- write(seq, path): `<name>.xml`, then `<name>.plan.json` with the XML's SHA-256.
- read(path): an XML file. With a sidecar written for exactly that XML, the planning comes back as it was saved;
  without one (a file from the Debug Harness, by hand, or changed since), the coverage is read from the XML alone.
  A YAML file from the old editor is imported once (C-8).
- issues(seq): the library's check of the XML the sequence would write, and what the XML can't say.

How the planning model maps onto the XML:
  conditions any test uses -> the env-preset table (soak in minutes; current limits and Split_Enable kept)
  a test's conditions      -> Exclude: the temperatures it doesn't run at. The runner excludes by Temperature
                              alone (Resolve before release: see temperature_conflicts)
  a test's splits          -> IncludeSplitList, e.g. "A,C,E" (the runner doesn't apply it yet)
  cell settings            -> TestInstanceOverrides <prop name="SECTION.name">; a test whose cells differ is
                              written as one instance per set of settings, each excluding the others' temperatures
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import yaml

from test_sequence import (ArrayOfTestSequence, Channel, Conditions, EnvPreset, OverrideProp, TestGroup,
                           TestInstance, TestSequence, check, format_env_preset, parse_env_preset, parse_filter,
                           parse_sequence, sequence_to_xml)
from test_sequence import Condition as Row
from test_sequence.filters import excludes

from .model import (ALL, DEFAULT_RAILS, FIXED_KEYS, SAMPLE_DEFAULTS, SOAK, SPLITS, Condition, Message, Rule,
                    Sequence, Sweep, Test, fmt_num)

SIDECAR_SUFFIX = ".plan.json"
SIDECAR_VERSION = 1
TEMPERATURE, SOAK_TIME = "Temperature", "Soak Time"
SPLIT_ENABLE = "Split_Enable"
SPLIT_LIST = "IncludeSplitList"
DEFAULT_SPLITS = ["A"]   # a test the XML gives no splits (Q-16 leaves their meaning open)


@dataclass(frozen=True)
class Opened:
    """A file as the editor opened it, and what the user should know about how it was read."""
    sequence: Sequence
    path: Path              # where Save writes: the XML (for a YAML import, the XML beside it)
    notes: tuple[str, ...]


def sidecar_path(xml_path: Path) -> Path:
    return xml_path.with_name(xml_path.stem + SIDECAR_SUFFIX)


# ------------------------------------------------------------------------------------------------------------ write

def write(seq: Sequence, path: str | Path) -> Path:
    """Writes `<stem>.xml` and its sidecar; returns the XML's path. The XML is built first, so if it can't be
    written (ValueError, e.g. text XML can't hold) neither file is touched."""
    path = Path(path).with_suffix(".xml")
    xml = to_xml(seq)
    path.write_text(xml, encoding="utf-8")
    sidecar_path(path).write_text(json.dumps(_planning(seq, xml), indent=2) + "\n", encoding="utf-8")
    return path


def to_xml(seq: Sequence) -> str:
    """The runner's file. ValueError if it can't be written: text XML can't hold (control characters), or the
    library's SequenceFileError if the schema wouldn't accept it."""
    return sequence_to_xml(to_model(seq)).decode("utf-8")


def to_model(seq: Sequence) -> ArrayOfTestSequence:
    used = used_conditions(seq)
    all_temps = list(dict.fromkeys(c.temp for c in used))
    instances = []
    for test in seq.tests:
        conds, splits = seq.conditions_for(test), seq.splits_for(test)
        if not conds or not splits:
            continue
        groups: dict[str, list[str]] = {}   # one instance per distinct set of cell settings
        for c in conds:
            groups.setdefault(_settings_key(seq, test.name, c), []).append(c)
        for names in groups.values():
            temps = {seq.condition(n).temp for n in names}
            excluded = [{TEMPERATURE: _json_number(x)} for x in all_temps if x not in temps]
            settings = seq.cell_settings.get((test.name, names[0]), {})
            instances.append(TestInstance(
                group_name=test.tag, name=test.name, test_type=test.test_type, selected=True,
                description=test.description,
                deprecated_lists=((SPLIT_LIST, ",".join(sorted(splits))),),
                exclude=json.dumps(excluded) if excluded else None,
                overrides=tuple(OverrideProp(k, v) for k, v in settings.items()) or None))
    table = format_env_preset(_columns(seq, used), tuple(_row(seq, c, i) for i, c in enumerate(used)))
    sequence = TestSequence(
        name=seq.name, dut_position=int(seq.defaults["dut_position"]), dut_enabled=True,
        groups=(TestGroup(seq.name, tuple(instances), selected=True),),
        conditions=Conditions(EnvPreset(seq.name, f"\n{table}\n"), seq.release_dir))
    return ArrayOfTestSequence((sequence,))


def used_conditions(seq: Sequence) -> list[Condition]:
    used = seq.used()
    return [c for c in seq.conditions if c.name in used]


def _columns(seq: Sequence, conds: list[Condition]) -> tuple[str, ...]:
    split = (SPLIT_ENABLE,) if any(c.split_enable is not None for c in conds) else ()
    return (TEMPERATURE, SOAK_TIME, *seq.rails, *split)


def _row(seq: Sequence, cond: Condition, index: int) -> Row:
    channels = tuple(Channel(r, seq.value(cond, r), cond.current_limits.get(r)) for r in seq.rails)
    return Row(index, cond.temp, seq.value(cond, SOAK) * 60.0, channels, cond.split_enable)


def _settings_key(seq: Sequence, test: str, cond: str) -> str:
    return json.dumps(sorted(seq.cell_settings.get((test, cond), {}).items()))


def _json_number(v: float) -> int | float:
    """25 rather than 25.0 in Exclude, as the schema's example writes it."""
    return int(v) if float(v).is_integer() else v


def _planning(seq: Sequence, xml: str) -> dict:
    """The sidecar: only what the XML can't express, tied to the XML it was written with."""
    used = {c.name: i for i, c in enumerate(used_conditions(seq))}
    return {
        "version": SIDECAR_VERSION,
        "xml_sha256": _sha256(xml),
        "defaults": {k: seq.defaults[k] for k in seq.default_keys if k != "dut_position"},
        # every condition in the editor's order; one the XML has is its env-preset row, one it hasn't is unused
        "conditions": [{"name": c.name, "sweep": c.sweep, "row": used[c.name]} if c.name in used else
                       {"name": c.name, "sweep": c.sweep, "temp": c.temp, "overrides": dict(c.overrides)}
                       for c in seq.conditions],
        "sweeps": [{"id": sw.id, "start": sw.start, "end": sw.end, "step": sw.step, "prefix": sw.prefix,
                    "overrides": dict(sw.overrides)} for sw in seq.sweeps],
        "rules": [{"kind": r.kind, "value": r.value, "at": r.at, "splits": sorted(r.splits)} for r in seq.rules],
        "overrides": [{"test": t, "condition": c, "run": v} for (t, c), v in seq.overrides.items()],
        "split_overrides": {t: sorted(s) for t, s in seq.split_overrides.items()},
        # which cells have settings: the XML has the values, but by temperature, which two conditions can share
        "cells": [[t, c] for t, c in seq.cell_settings],
        "tests": [t.name for t in seq.tests],   # in the editor's order; tests that run nowhere aren't in the XML
        "tags": {t.name: t.tag for t in seq.tests},
    }


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------------------------------------------------- read

def read(path: str | Path) -> Opened:
    """Opens a sequence file: `.xml` (with its sidecar if it matches) or an old editor's `.yaml`. ValueError (the
    library's SequenceFileError included) if the file can't be read; nothing about it is guessed."""
    path = Path(path)
    if path.suffix.lower() in (".yaml", ".yml"):
        seq = from_yaml(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
        return Opened(seq, path.with_suffix(".xml"),
                      (f"Imported {path.name} from the old editor; Save writes {path.stem}.xml and "
                       f"{sidecar_path(path.with_suffix('.xml')).name}",))
    xml = path.read_text(encoding="utf-8")
    planning, notes = None, []
    side = sidecar_path(path)
    if not side.exists():
        notes.append(f"No {side.name} beside it, so it was read from the XML alone: conditions are named by "
                     "temperature and each test's runs are set cell by cell")
    else:
        try:
            planning = json.loads(side.read_text(encoding="utf-8"))
        except ValueError:
            notes.append(f"{side.name} isn't readable, so rules and sweeps weren't restored")
        if planning is not None and (planning.get("version") != SIDECAR_VERSION
                                     or planning.get("xml_sha256") != _sha256(xml)):
            notes.append(f"{path.name} changed since {side.name} was written, so it was read from the XML alone: "
                         "rules and sweeps weren't restored")
            planning = None
    seq, read_notes = from_xml(xml, planning)
    return Opened(seq, path, tuple(notes + read_notes))


def from_xml(xml: str, planning: dict | None = None) -> tuple[Sequence, list[str]]:
    """The planning model of an XML file. With `planning` (a sidecar written for this XML) rules, sweeps, names
    and overrides are restored; without it every cell that runs is a manual cell and conditions are named by
    temperature."""
    model = parse_sequence(xml)
    notes: list[str] = []
    if len(model.sequences) != 1:
        raise ValueError(f"The file has {len(model.sequences)} DUT sequences; the editor edits files with one")
    s = model.sequences[0]
    table, table_issues = parse_env_preset(s.conditions.env_preset.text, "env-preset")
    errors = [i.message for i in table_issues if i.severity == "error"]
    if errors:
        raise ValueError(f"The condition table can't be read: {errors[0]}")
    rails = [c for c in table.columns[2:] if c and c != SPLIT_ENABLE]
    defaults = _defaults(planning, table.conditions, rails, s.dut_position)
    conditions = [_condition(row, rails, defaults) for row in table.conditions]
    instances = [i for g in s.groups for i in g.instances]

    if len(s.groups) > 1:
        notes.append(f"Its {len(s.groups)} groups are shown as one; Save writes one group")
    if any(not g.is_selected for g in s.groups) or any(not i.selected for i in instances):
        notes.append("Some groups or instances aren't selected in the file; Save writes them selected")
    dropped = sorted({name for i in instances for name in _unkept(i)})
    if s.limit or s.dut_type or s.comments or model.folder_id is not None:
        dropped.append("the sequence's Limit, DUT_type, Comments or FolderID")
    if dropped:
        notes.append(f"Save doesn't keep {', '.join(dropped)}")

    tests: dict[str, Test] = {}
    runs: dict[str, set[int]] = {}         # test -> the rows it runs at
    splits: dict[str, set[str]] = {}
    cell: dict[tuple[str, int], dict[str, str]] = {}
    for inst in instances:
        tests.setdefault(inst.name, Test(inst.name, inst.group_name, inst.description, test_type=inst.test_type))
        rows, _ = parse_filter(inst.exclude, inst.name)   # as the runner applies it: by temperature alone
        at = {i for i, row in enumerate(table.conditions) if not excludes(rows, row.temperature_c)}
        runs.setdefault(inst.name, set()).update(at)
        letters = dict(inst.deprecated_lists).get(SPLIT_LIST)
        if letters is not None:
            splits.setdefault(inst.name, set()).update(x for x in SPLITS if x in letters.upper())
        for i in at:
            for prop in inst.overrides or ():
                if prop.name:
                    cell.setdefault((inst.name, i), {})[prop.name] = prop.value or ""
    if any(t not in splits for t in tests):
        notes.append(f"Tests without an {SPLIT_LIST} run on split {''.join(DEFAULT_SPLITS)}")

    seq = Sequence(s.name, defaults, conditions, list(tests.values()), rails=rails, release_dir=s.conditions.release_dir)
    names = _restore_planning(seq, planning) if planning else _name_by_temperature(seq)
    temps = [row.temperature_c for row in table.conditions]
    for name, rows in runs.items():
        _match_coverage(seq, seq.test(name), names, temps, rows)
        wanted = splits.get(name, set(DEFAULT_SPLITS))
        if seq.splits_for(seq.test(name)) != wanted:
            seq.split_overrides[name] = wanted
    cells = {(str(t), str(c)) for t, c in planning.get("cells", [])} if planning else None
    for (test, i), values in cell.items():
        # the XML says which temperature, so only where the test runs and, with a plan, the cells it names
        if seq.runs_at(seq.test(test), names[i]) and (cells is None or (test, names[i]) in cells):
            seq.cell_settings[(test, names[i])] = values
    seq.sort_conditions()
    return seq, notes


def _match_coverage(seq: Sequence, test: Test, names: list[str], temps: list[float], rows: set[int]) -> None:
    """Makes the plan run `test` where the XML does. The XML's coverage wins, but it says only which
    temperatures a test runs at: where the plan agrees about a temperature, its conditions are left as planned."""
    for temp in dict.fromkeys(temps):
        at = [names[i] for i, t in enumerate(temps) if t == temp]
        runs = any(i in rows for i, t in enumerate(temps) if t == temp)
        if any(seq.runs_at(test, n) for n in at) != runs:
            for n in at:
                if seq.runs_at(test, n) != runs:
                    seq.toggle_cell(test.name, n)


def _defaults(planning: dict | None, rows: tuple[Row, ...], rails: list[str], dut_position: int) -> dict[str, float]:
    """The sidecar's defaults; without one, each column's most common value (first row on a tie)."""
    saved = (planning or {}).get("defaults", {})

    def common(values: list[float], fallback: float) -> float:
        return Counter(values).most_common(1)[0][0] if values else fallback

    out: dict[str, float] = {"dut_position": dut_position}
    out[SOAK] = float(saved[SOAK]) if SOAK in saved else common([r.soak_s / 60.0 for r in rows], SAMPLE_DEFAULTS[SOAK])
    for rail in rails:
        if rail in saved:
            out[rail] = float(saved[rail])
        else:
            out[rail] = common([c.voltage_v for r in rows if (c := r.channel(rail))], 0.0)
    return out


def _condition(row: Row, rails: list[str], defaults: dict[str, float]) -> Condition:
    values = {SOAK: row.soak_s / 60.0, **{c.name: c.voltage_v for c in row.channels if c.name in rails}}
    return Condition("", row.temperature_c, {k: v for k, v in values.items() if v != defaults.get(k)},
                     current_limits={c.name: c.current_limit_a for c in row.channels if c.current_limit_a is not None},
                     split_enable=row.split_enable)


def _name_by_temperature(seq: Sequence) -> list[str]:
    for cond in seq.conditions:
        cond.name = seq.auto_condition_name(cond.temp)
    return seq.condition_names


def _restore_planning(seq: Sequence, planning: dict) -> list[str]:
    """Names, sweeps, unused conditions, rules and overrides from the sidecar. Returns the rows' names."""
    rows = list(seq.conditions)
    ordered = []
    for entry in planning.get("conditions", []):
        if "row" in entry:
            cond = rows[int(entry["row"])]
        else:
            cond = Condition("", float(entry["temp"]), {k: float(v) for k, v in entry.get("overrides", {}).items()})
        cond.name, cond.sweep = str(entry["name"]), str(entry.get("sweep", ""))
        ordered.append(cond)
    seq.conditions = ordered
    seq.sweeps = [Sweep(str(sw["id"]), float(sw["start"]), float(sw["end"]), float(sw["step"]),
                        str(sw.get("prefix", "")), {k: float(v) for k, v in sw.get("overrides", {}).items()})
                  for sw in planning.get("sweeps", [])]
    seq.rules = [Rule(r["kind"], str(r["value"]), r["at"] if r["at"] == ALL else [str(a) for a in r["at"]],
                      [str(x) for x in r["splits"]]) for r in planning.get("rules", [])]
    tags = planning.get("tags", {})
    in_xml = {t.name: t for t in seq.tests}
    order = [str(name) for name in planning.get("tests", [])]
    seq.tests = [in_xml.get(name) or Test(name, str(tags.get(name, ""))) for name in order] + \
                [t for t in seq.tests if t.name not in order]
    seq.overrides = {(o["test"], o["condition"]): bool(o["run"]) for o in planning.get("overrides", [])}
    seq.split_overrides = {t: set(s) for t, s in planning.get("split_overrides", {}).items()}
    return [c.name for c in rows]


def _unkept(i: TestInstance) -> list[str]:
    names = [name for name, text in i.deprecated_lists if name != SPLIT_LIST and text.strip()]
    for name, value in (("ActionBlockInstanceList", i.action_blocks), ("PHYName", i.phy_name),
                        ("Include", i.include), ("TestTypeGUID", i.type_guid), ("TestTime", i.time_secs),
                        ("TestTime", i.time_mins), ("TestTime", i.time_hours), ("UseExcludeList", i.use_exclude_list)):
        if value:
            names.append(name)
    return names


# ------------------------------------------------------------------------------------------------- old editor YAML

def from_yaml(d: dict) -> Sequence:
    """A sequence the old editor saved as YAML (soak in seconds, properties as Python values)."""
    raw_defaults = dict(d.get("defaults") or {})
    if "soak_s" in raw_defaults:
        raw_defaults[SOAK] = float(raw_defaults.pop("soak_s")) / 60.0
    # Files saved before rails were configurable have no "rails" list: use their default keys.
    rails = [str(r) for r in d.get("rails") or [k for k in raw_defaults if k not in FIXED_KEYS]] or list(DEFAULT_RAILS)
    defaults = {k: float(raw_defaults.get(k, SAMPLE_DEFAULTS.get(k, 0.0))) for k in [*FIXED_KEYS, *rails]}

    def minutes(values: dict) -> dict[str, float]:
        return {(SOAK if k == "soak_s" else k): float(v) / (60.0 if k == "soak_s" else 1.0) for k, v in values.items()}

    conds = []
    for c in d.get("conditions", []):
        c = dict(c)
        name, temp, sweep = str(c.pop("name")), float(c.pop("temp")), str(c.pop("sweep", ""))
        conds.append(Condition(name, temp, minutes(c), sweep=sweep))
    sections = {}   # an old property's section, to name its override SECTION.name
    tests = []
    for t in d.get("tests", []):
        tests.append(Test(str(t["name"]), str(t["tag"]), str(t.get("description", ""))))
        for p in t.get("properties") or []:
            sections[(str(t["name"]), str(p["name"]))] = str(p["section"])
    rules = []
    for r in d.get("rules", []):
        kind = "tag" if "tag" in r else "test"
        rules.append(Rule(kind, str(r[kind]), r.get("at", ALL), list(str(r.get("splits", "A")))))
    seq = Sequence(str(d.get("name", "Untitled")), defaults, conds, tests, rules, rails=rails,
                   release_dir=str(d.get("release_dir") or ""))
    seq.sort_conditions()
    for o in d.get("overrides", []) or []:
        seq.overrides[(o["test"], o["condition"])] = bool(o["run"])
    for t, s in (d.get("split_overrides") or {}).items():
        seq.split_overrides[t] = set(str(s))
    for sw in d.get("sweeps") or []:
        seq.sweeps.append(Sweep(str(sw["id"]), float(sw["start"]), float(sw["end"]), float(sw["step"]),
                                str(sw.get("prefix", "")), minutes(sw.get("overrides") or {})))
    for cs in d.get("cell_settings") or []:
        test = str(cs["test"])
        seq.cell_settings[(test, cs["condition"])] = {
            f"{sections.get((test, k), 'TEST_PROPERTIES')}.{k}": _file_text(v) for k, v in cs["values"].items()}
    return seq


def _file_text(value: object) -> str:
    """An old property value as an instance file writes it (True, [1.5, 2.0], 20)."""
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, list):
        return "[" + ", ".join(str(v) for v in value) + "]"
    return str(value)


# ----------------------------------------------------------------------------------------------------------- checks

def issues(seq: Sequence) -> list[Message]:
    """What's wrong with the file this sequence would write: the shared library's check (F-3), and what the XML
    can't say."""
    out: list[Message] = []
    if not float(seq.defaults["dut_position"]).is_integer():
        out.append(Message("error", f"DUT position must be a whole number, not {fmt_num(seq.defaults['dut_position'])}"))
        return out
    try:
        model = to_model(seq)
        to_xml(seq)
    except ValueError as e:
        return [Message("error", f"The XML can't be written: {e}")]
    instances = model.sequences[0].groups[0].instances
    found: dict[tuple[str, str], list[str]] = {}    # one line per problem, naming the instances it's about
    for issue in check(model):
        found.setdefault((issue.severity, issue.message), []).append(_instance(issue.path, instances))
    for (severity, message), where in found.items():
        names = list(dict.fromkeys(w for w in where if w))
        level = {"error": "error", "warning": "warn"}.get(severity, "info")
        if len(names) == 1:
            out.append(Message(level, f"{names[0]}: {message}"))
        else:
            out.append(Message(level, message + (f" ({len(names)} tests)" if names else "")))
    for test, temp, names in temperature_conflicts(seq):
        out.append(Message("warn", f"Resolve before release: {test} differs between {', '.join(names)} "
                                   f"(all {fmt_num(temp)} °C). The runner picks conditions by temperature alone, "
                                   "so the XML runs it at all of them"))
    if not seq.release_dir.strip():
        out.append(Message("warn", "No release folder set (release_dir): the runner looks for the test instances "
                                   "there"))
    return out


_INSTANCE = re.compile(r"TestInstanceList\[(\d+)\]")


def _instance(path: str, instances: tuple[TestInstance, ...]) -> str:
    """The instance an issue is about, by name rather than by its index in the file; "" if none."""
    m = _INSTANCE.search(path)
    return instances[int(m[1])].name if m and int(m[1]) < len(instances) else ""


def temperature_conflicts(seq: Sequence) -> list[tuple[str, float, list[str]]]:
    """(test, temperature, condition names) where a test's conditions or cell settings differ between conditions of
    one temperature: the runner can't tell those apart. Resolve before release."""
    out = []
    by_temp: dict[float, list[str]] = {}
    for c in used_conditions(seq):
        by_temp.setdefault(c.temp, []).append(c.name)
    for test in seq.tests:
        conds = set(seq.conditions_for(test))
        if not conds:
            continue
        for temp, names in by_temp.items():
            if len(names) < 2:
                continue
            runs = [n in conds for n in names]
            settings = {_settings_key(seq, test.name, n) for n in names if n in conds}
            if any(runs) and (not all(runs) or len(settings) > 1):
                out.append((test.name, temp, names))
    return out
