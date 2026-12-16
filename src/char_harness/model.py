"""Sequence data model. Pure Python, no Qt, so it can be unit-tested and reused.

A sequence is:
  * defaults   - values every condition starts from (soak, DUT position, rails)
  * conditions - named environment points; each states only what differs from defaults
  * tests      - test names with a tag
  * rules      - "tests matching X run at conditions Y on splits Z"
  * overrides  - per (test, condition) exceptions to the rules
  * split_overrides - per test exceptions to the rule splits

Everything the UI shows (coverage grid, run plan, validation, XML) is derived.
"""
from __future__ import annotations

import ast
import copy
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
import json

import yaml

from test_sequence import model as ts
from test_sequence.sequence_xml import sequence_to_xml

# Rails a new sequence starts with. Each sequence keeps its own list (Sequence.rails),
# so a file or Excel sheet with extra rail rows still loads.
DEFAULT_RAILS = ["VDD_DIG", "VDD_VREG", "VDD_IO", "VDD_PA", "VDD_RF", "VDD_ANA", "VDD_DEC"]
RAILS = DEFAULT_RAILS  # backwards-compatible alias
SPLITS = list("ABCDEF")
ALL = "all"

FIXED_KEYS = ["soak_s", "dut_position"]
DEFAULT_LABELS = {"soak_s": "Soak", "dut_position": "DUT pos"}
DEFAULT_UNITS = {"soak_s": "s", "dut_position": ""}

TEMP_RANGE = (-60.0, 150.0)
RAIL_RANGE = (0.0, 3.8)
MIN_PER_RUN = 3
MIN_PER_TEMP_CHANGE = 30
MAX_SWEEP_POINTS = 50


def label(key: str) -> str:
    return DEFAULT_LABELS.get(key, key)


def unit(key: str) -> str:
    return DEFAULT_UNITS.get(key, "V")


def short_label(key: str) -> str:
    """Compact label for headers and chips: VDD_IO → IO, soak_s → Soak."""
    return label(key).removeprefix("VDD_")


def fmt_num(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def fmt(key: str, v: float) -> str:
    return f"{fmt_num(v)} {unit(key)}".strip()


def splits_label(splits: list[str]) -> str:
    s = sorted(splits)
    return "A–F" if s == SPLITS else ", ".join(s)


@dataclass
class Condition:
    name: str
    temp: float
    overrides: dict[str, float] = field(default_factory=dict)  # rail or soak_s -> value
    sweep: str = ""   # id of the Sweep this condition belongs to, "" for a standalone condition

    @property
    def labeled(self) -> bool:
        """False for names generated from the temperature (85C, 85C_2): those conditions
        have no label of their own and are shown by temperature only."""
        return not re.fullmatch(re.escape(fmt_num(self.temp)) + r"C(_\d+)?", self.name)

    @property
    def display(self) -> str:
        """What the UI calls this condition: its label, or its temperature if unlabeled."""
        return self.name if self.labeled else f"{fmt_num(self.temp)} °C"


@dataclass
class PropDef:
    """A test property and its default, e.g. TEST_PROPERTIES / supply_voltage_list = [3.0, 3.1, 3.0].

    In the real tool these come from the test's own definition file; here they're
    sample values (see SAMPLE_PROPS) shaped like the old Test Executor's properties.
    """
    section: str
    name: str
    default: object


def fmt_value(v: object) -> str:
    """How a property value is shown and edited: strings bare, everything else as a literal."""
    return v if isinstance(v, str) else repr(v)


def kind_of(v: object) -> str:
    if isinstance(v, bool):
        return "true/false"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, list):
        return "list, e.g. [3.0, 3.1]"
    if isinstance(v, dict):
        return "dict, e.g. {'trim1': 3.0}"
    return "text"


def parse_value(text: str, default: object) -> object:
    """Parse `text` as the same kind of value as `default`, or raise ValueError."""
    text = text.strip()
    if isinstance(default, str):
        return text
    try:
        v = ast.literal_eval(text)
    except (ValueError, SyntaxError):
        raise ValueError(f"Expected a {kind_of(default)}") from None
    if isinstance(default, bool):
        ok = isinstance(v, bool)
    elif isinstance(default, (int, float)):
        ok = isinstance(v, (int, float)) and not isinstance(v, bool)
    else:
        ok = isinstance(v, type(default))
    if not ok:
        raise ValueError(f"Expected a {kind_of(default)}")
    return v


SWEEP_REF = "sweep:"   # rules can target a whole sweep as "sweep:<id>"


@dataclass
class Sweep:
    """A temperature sweep kept as one unit. Its member conditions (one per temperature)
    are ordinary conditions tagged with the sweep's id; editing the sweep regenerates them."""
    id: str
    start: float
    end: float
    step: float
    prefix: str = ""
    overrides: dict[str, float] = field(default_factory=dict)

    @property
    def title(self) -> str:
        return self.prefix or "Sweep"

    @property
    def range_text(self) -> str:
        return f"{fmt_num(self.start)} → {fmt_num(self.end)} °C · step {fmt_num(self.step)}"


@dataclass
class Test:
    name: str
    tag: str
    description: str = ""
    props: list[PropDef] = field(default_factory=list)

    def prop(self, name: str) -> PropDef:
        for p in self.props:
            if p.name == name:
                return p
        raise ValueError(f"{self.name} has no property {name}")


@dataclass
class Rule:
    kind: Literal["tag", "test"]
    value: str
    at: list[str] | Literal["all"]
    splits: list[str]

    def matches(self, test: Test) -> bool:
        return (self.kind == "tag" and self.value == test.tag) or (
            self.kind == "test" and self.value == test.name)


@dataclass
class Message:
    level: Literal["error", "warn", "ok", "info"]
    text: str


@dataclass
class Sequence:
    name: str
    defaults: dict[str, float]
    conditions: list[Condition] = field(default_factory=list)
    tests: list[Test] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    overrides: dict[tuple[str, str], bool] = field(default_factory=dict)
    split_overrides: dict[str, set[str]] = field(default_factory=dict)
    rails: list[str] = field(default_factory=lambda: list(DEFAULT_RAILS))
    # Per-cell property overrides: (test, condition) -> {property: value}
    cell_settings: dict[tuple[str, str], dict[str, object]] = field(default_factory=dict)
    sweeps: list[Sweep] = field(default_factory=list)
    release_dir: str = ""   # Conditions/release_dir: where the runner finds the test instances

    # ------------------------------------------------------------ lookups
    @property
    def default_keys(self) -> list[str]:
        return [*FIXED_KEYS, *self.rails]

    @property
    def override_keys(self) -> list[str]:
        """What a condition can override, in display order."""
        return ["soak_s", *self.rails]

    @property
    def condition_names(self) -> list[str]:
        return [c.name for c in self.conditions]

    @property
    def test_names(self) -> list[str]:
        return [t.name for t in self.tests]

    @property
    def tags(self) -> list[str]:
        return sorted({t.tag for t in self.tests})

    def condition(self, name: str) -> Condition:
        return next(c for c in self.conditions if c.name == name)

    def test(self, name: str) -> Test:
        return next(t for t in self.tests if t.name == name)

    def value(self, cond: Condition, key: str) -> float:
        return cond.overrides.get(key, self.defaults[key])

    def ordered_overrides(self, cond: Condition) -> list[tuple[str, float]]:
        """A condition's overrides in rail order (soak first)."""
        return [(k, cond.overrides[k]) for k in self.override_keys if k in cond.overrides]

    # ------------------------------------------------------------ expansion
    def rule_conditions(self, test: Test) -> set[str]:
        out: set[str] = set()
        for r in self.rules:
            if r.matches(test):
                out.update(self.condition_names if r.at == ALL else self.expand_targets(r.at))
        return out & set(self.condition_names)

    def expand_targets(self, at: list[str]) -> list[str]:
        """Condition names for a rule's targets; "sweep:<id>" means every current member."""
        out = []
        for a in at:
            if a.startswith(SWEEP_REF):
                out += [c.name for c in self.members(a[len(SWEEP_REF):])]
            else:
                out.append(a)
        return out

    def rule_splits(self, test: Test) -> set[str]:
        out: set[str] = set()
        for r in self.rules:
            if r.matches(test):
                out.update(r.splits)
        return out

    def runs_at(self, test: Test, cond: str) -> bool:
        o = self.overrides.get((test.name, cond))
        return o if o is not None else cond in self.rule_conditions(test)

    def splits_for(self, test: Test) -> set[str]:
        return self.split_overrides.get(test.name, self.rule_splits(test))

    def cell_state(self, test: Test, cond: str) -> str:
        """'rule' (on via rule), 'on'/'off' (manual override), '' (not run)."""
        o = self.overrides.get((test.name, cond))
        if o is None:
            return "rule" if cond in self.rule_conditions(test) else ""
        return "on" if o else "off"

    def conditions_for(self, test: Test) -> list[str]:
        return [c for c in self.condition_names if self.runs_at(test, c)]

    # ------------------------------------------------------------ edits
    def toggle_cell(self, test_name: str, cond: str) -> None:
        key = (test_name, cond)
        if key in self.overrides:
            del self.overrides[key]
        else:
            self.overrides[key] = cond not in self.rule_conditions(self.test(test_name))

    def toggle_split(self, test_name: str, letter: str) -> None:
        test = self.test(test_name)
        cur = set(self.splits_for(test))
        cur.symmetric_difference_update({letter})
        if cur == self.rule_splits(test):
            self.split_overrides.pop(test_name, None)
        else:
            self.split_overrides[test_name] = cur

    def add_test(self, name: str, tag: str, description: str = "") -> None:
        name, tag = name.strip(), tag.strip()
        if not name:
            raise ValueError("Enter a test name")
        if not tag:
            raise ValueError("Enter a tag")
        if name in self.test_names:
            raise ValueError(f"A test named {name} already exists")
        self.tests.append(Test(name, tag, description.strip(), sample_props()))

    def remove_test(self, name: str) -> None:
        self.tests = [t for t in self.tests if t.name != name]
        self.cell_settings = {k: v for k, v in self.cell_settings.items() if k[0] != name}
        self.overrides = {k: v for k, v in self.overrides.items() if k[0] != name}
        self.split_overrides.pop(name, None)
        self.rules = [r for r in self.rules if not (r.kind == "test" and r.value == name)]

    def auto_condition_name(self, temp: float, original: str | None = None, prefix: str = "") -> str:
        """Name for a condition saved without one: 85C, then 85C_2, 85C_3 … (or prefix_85C)."""
        base = f"{prefix}_{fmt_num(temp)}C" if prefix else f"{fmt_num(temp)}C"
        taken = set(self.condition_names) - {original}
        name, n = base, 2
        while name in taken:
            name, n = f"{base}_{n}", n + 1
        return name

    def upsert_condition(self, cond: Condition, original: str | None = None) -> None:
        """Add (original is None) or replace a condition. A blank name is auto-generated."""
        if not TEMP_RANGE[0] <= cond.temp <= TEMP_RANGE[1]:
            raise ValueError(f"Temperature must be between {TEMP_RANGE[0]:g} and {TEMP_RANGE[1]:g} °C")
        cond.name = cond.name.strip() or self.auto_condition_name(cond.temp, original)
        if any(ch in cond.name for ch in ",\n"):
            raise ValueError("Condition names can't contain commas")
        if cond.name != original and cond.name in self.condition_names:
            raise ValueError(f"A condition named {cond.name} already exists")
        for k, v in cond.overrides.items():
            if k not in self.override_keys:
                raise ValueError(f"{k} isn't a rail in this sequence")
            if k in self.rails and not RAIL_RANGE[0] <= v <= RAIL_RANGE[1]:
                raise ValueError(f"{k} must be between {RAIL_RANGE[0]:g} and {RAIL_RANGE[1]:g} V")
            if k == "soak_s" and v < 0:
                raise ValueError("Soak can't be negative")
        # drop "overrides" that equal the default
        cond.overrides = {k: v for k, v in cond.overrides.items() if v != self.defaults.get(k)}
        if original is None:
            self.conditions.append(cond)
        else:
            i = self.condition_names.index(original)
            cond.sweep = cond.sweep or self.conditions[i].sweep
            self.conditions[i] = cond
            if cond.name != original:
                self._rename_condition(original, cond.name)
        self.sort_conditions()

    def sort_conditions(self) -> None:
        """Keep conditions ordered by temperature (stable: equal temps keep their order)."""
        self.conditions.sort(key=lambda c: c.temp)

    @staticmethod
    def sweep_temps(start: float, end: float, step: float) -> list[float]:
        """Temperatures from start to end (either direction) every `step` °C.

        Both ends are always included; if the step doesn't land exactly on `end`,
        the last interval is shorter. -40 → 85 step 25 gives -40, -15, 10, 35, 60, 85.
        """
        if step <= 0:
            raise ValueError("Step must be greater than 0")
        if start == end:
            return [start]
        direction = 1 if end > start else -1
        n_full = int(abs(end - start) // step + 1e-9)
        if n_full + 2 > MAX_SWEEP_POINTS:
            raise ValueError(f"That's more than {MAX_SWEEP_POINTS} conditions — use a bigger step")
        temps = [round(start + direction * i * step, 6) for i in range(n_full + 1)]
        if abs(temps[-1] - end) > 1e-6:
            temps.append(end)
        return temps

    # ------------------------------------------------------------ sweeps
    def sweep(self, sweep_id: str) -> Sweep:
        for sw in self.sweeps:
            if sw.id == sweep_id:
                return sw
        raise ValueError(f"No sweep {sweep_id}")

    def members(self, sweep_id: str) -> list[Condition]:
        return [c for c in self.conditions if c.sweep == sweep_id]

    def _commit(self, trial: Sequence) -> None:
        for f in ("conditions", "rules", "overrides", "cell_settings", "sweeps"):
            setattr(self, f, getattr(trial, f))

    def add_sweep(self, start: float, end: float, step: float,
                  overrides: dict[str, float], prefix: str = "") -> list[str]:
        """Add a sweep: one member condition per temperature, all with the same overrides.
        All-or-nothing: if any member is invalid, nothing is added."""
        prefix = prefix.strip()
        if any(ch in prefix for ch in ",\n"):
            raise ValueError("Name prefix can't contain commas")
        temps = self.sweep_temps(start, end, step)
        n = 1
        while any(sw.id == f"s{n}" for sw in self.sweeps):
            n += 1
        sw = Sweep(f"s{n}", start, end, step, prefix, dict(overrides))
        trial = copy.deepcopy(self)
        names = []
        for t in temps:
            cond = Condition(trial.auto_condition_name(t, prefix=prefix), t, dict(overrides), sweep=sw.id)
            trial.upsert_condition(cond)
            names.append(cond.name)
        trial.sweeps.append(sw)
        self._commit(trial)
        return names

    def update_sweep(self, sweep_id: str, start: float, end: float, step: float,
                     overrides: dict[str, float], prefix: str = "") -> list[str]:
        """Change a sweep and regenerate its members. A temperature that's still in the
        sweep keeps its condition, so rules, run/skip overrides and per-cell settings there
        survive; temperatures no longer in the sweep are removed; new ones are added."""
        prefix = prefix.strip()
        if any(ch in prefix for ch in ",\n"):
            raise ValueError("Name prefix can't contain commas")
        temps = self.sweep_temps(start, end, step)
        trial = copy.deepcopy(self)
        sw = trial.sweep(sweep_id)
        old = {c.temp: c for c in trial.members(sweep_id)}
        for t, c in old.items():
            if t not in temps:
                trial.remove_condition(c.name)
        names = []
        for t in temps:
            if t in old:
                cur = old[t].name
                name = cur if prefix == sw.prefix else trial.auto_condition_name(t, original=cur, prefix=prefix)
                cond = Condition(name, t, dict(overrides), sweep=sweep_id)
                trial.upsert_condition(cond, original=cur)
            else:
                cond = Condition(trial.auto_condition_name(t, prefix=prefix), t, dict(overrides), sweep=sweep_id)
                trial.upsert_condition(cond)
            names.append(cond.name)
        sw.start, sw.end, sw.step, sw.prefix = start, end, step, prefix
        sw.overrides = dict(trial.condition(names[0]).overrides)   # minus values equal to defaults
        self._commit(trial)
        return names

    def remove_sweep(self, sweep_id: str) -> None:
        self.sweep(sweep_id)
        for c in self.members(sweep_id):
            self.remove_condition(c.name)
        ref = SWEEP_REF + sweep_id
        for r in self.rules:
            if r.at != ALL:
                r.at = [a for a in r.at if a != ref]
        self.sweeps = [sw for sw in self.sweeps if sw.id != sweep_id]

    def ungroup_sweep(self, sweep_id: str) -> list[str]:
        """Turn a sweep's members into ordinary conditions. Rules that targeted the whole
        sweep now list its members."""
        names = [c.name for c in self.members(sweep_id)]
        ref = SWEEP_REF + sweep_id
        for r in self.rules:
            if r.at != ALL and ref in r.at:
                i = r.at.index(ref)
                r.at = r.at[:i] + [n for n in names if n not in r.at] + r.at[i + 1:]
        for c in self.members(sweep_id):
            c.sweep = ""
        self.sweeps = [sw for sw in self.sweeps if sw.id != sweep_id]
        return names

    def _rename_condition(self, old: str, new: str) -> None:
        for r in self.rules:
            if r.at != ALL:
                r.at = [new if c == old else c for c in r.at]
        self.overrides = {(t, new if c == old else c): v for (t, c), v in self.overrides.items()}
        self.cell_settings = {(t, new if c == old else c): v for (t, c), v in self.cell_settings.items()}

    def remove_condition(self, name: str) -> None:
        self.conditions = [c for c in self.conditions if c.name != name]
        self.cell_settings = {k: v for k, v in self.cell_settings.items() if k[1] != name}
        for r in self.rules:
            if r.at != ALL:
                r.at = [c for c in r.at if c != name]
        self.overrides = {k: v for k, v in self.overrides.items() if k[1] != name}

    @staticmethod
    def _check_rule(rule: Rule) -> None:
        if rule.kind not in ("tag", "test"):
            raise ValueError("Rule must match a tag or a test")
        if not rule.value:
            raise ValueError("Pick what the rule matches")
        if rule.at != ALL and not rule.at:
            raise ValueError("Pick at least one condition")
        if not rule.splits:
            raise ValueError("Pick at least one split")

    def add_rule(self, rule: Rule) -> None:
        self._check_rule(rule)
        self.rules.append(rule)

    def update_rule(self, index: int, rule: Rule) -> None:
        if not 0 <= index < len(self.rules):
            raise ValueError("That rule no longer exists")
        self._check_rule(rule)
        self.rules[index] = rule

    def remove_rule(self, index: int) -> None:
        del self.rules[index]

    def set_default(self, key: str, text: str) -> None:
        try:
            v = float(text)
        except ValueError:
            raise ValueError(f"{label(key)} must be a number") from None
        if key in self.rails and not RAIL_RANGE[0] <= v <= RAIL_RANGE[1]:
            raise ValueError(f"{key} must be between {RAIL_RANGE[0]:g} and {RAIL_RANGE[1]:g} V")
        if key in ("soak_s", "dut_position") and v < 0:
            raise ValueError(f"{label(key)} can't be negative")
        self.defaults[key] = int(v) if key == "dut_position" else v
        # an override equal to the new default is no longer an override
        for c in self.conditions:
            if c.overrides.get(key) == self.defaults[key]:
                del c.overrides[key]

    # ------------------------------------------------------------ per-cell settings
    def cell_value(self, test: str, cond: str, prop: str) -> object:
        """Effective value of a property for one test at one condition."""
        over = self.cell_settings.get((test, cond), {})
        return over[prop] if prop in over else self.test(test).prop(prop).default

    def is_cell_overridden(self, test: str, cond: str, prop: str) -> bool:
        return prop in self.cell_settings.get((test, cond), {})

    def has_cell_settings(self, test: str, cond: str) -> bool:
        return bool(self.cell_settings.get((test, cond)))

    def set_cell_setting(self, cells: list[tuple[str, str]], prop: str, text: str) -> None:
        """Set a property on several cells at once. A value equal to the test's default
        removes the override. All-or-nothing: nothing changes if any cell rejects it."""
        if not cells:
            raise ValueError("Select a cell first")
        parsed = []
        for test, cond in cells:
            if cond not in self.condition_names:
                raise ValueError(f"No condition named {cond}")
            default = self.test(test).prop(prop).default
            try:
                parsed.append(parse_value(text, default))
            except ValueError as e:
                raise ValueError(f"{prop}: {e}") from None
        for (test, cond), value in zip(cells, parsed):
            over = self.cell_settings.setdefault((test, cond), {})
            if value == self.test(test).prop(prop).default:
                over.pop(prop, None)
            else:
                over[prop] = value
            if not over:
                del self.cell_settings[(test, cond)]

    def reset_cell_setting(self, cells: list[tuple[str, str]], prop: str) -> None:
        for key in cells:
            over = self.cell_settings.get(key)
            if over:
                over.pop(prop, None)
                if not over:
                    del self.cell_settings[key]

    # ------------------------------------------------------------ search
    def search(self, query: str) -> tuple[list[str], list[str], list[str]]:
        """Filter the coverage matrix. Returns (tests, conditions, unmatched terms).

        Space-separated terms, all of which must match:
          rx, sleep      test name or tag contains the text      → filters rows
          hot, lowio     condition label contains the text       → filters columns
          85             exact temperature                       → filters columns
          -30..0  >50  <=-20                                     temperature range → columns
        A term that matches nothing leaves no rows.
        """
        tests, conds, unmatched = list(self.test_names), list(self.condition_names), []
        for term in query.split():
            low = term.lower()
            rng = _temp_filter(term)
            if rng:
                conds = [c for c in conds if rng(self.condition(c).temp)]
                continue
            t_hit = {t.name for t in self.tests if low in t.name.lower() or low in t.tag.lower()}
            c_hit = {c.name for c in self.conditions
                     if (c.labeled and low in c.name.lower()) or low in c.display.lower().replace(" ", "")}
            if t_hit:
                tests = [t for t in tests if t in t_hit]
            elif c_hit:
                conds = [c for c in conds if c in c_hit]
            else:
                unmatched.append(term)
                tests = []
        return tests, conds, unmatched

    # ------------------------------------------------------------ run plan
    def used(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for t in self.tests:
            if not self.splits_for(t):
                continue
            for c in self.condition_names:
                if self.runs_at(t, c):
                    out.setdefault(c, []).append(t.name)
        return out

    def temp_order(self) -> list[float]:
        temps = sorted({self.condition(c).temp for c in self.used()}, reverse=True)
        if 25 in temps:  # start at room temp, then hot, then cold
            temps.remove(25)
            temps.insert(0, 25)
        return temps

    def run_count(self) -> int:
        return sum(len(self.splits_for(t)) for t in self.tests for c in self.condition_names
                   if self.runs_at(t, c))

    def temp_changes(self) -> int:
        return max(len(self.temp_order()) - 1, 0)

    def duration_minutes(self) -> int:
        return self.run_count() * MIN_PER_RUN + self.temp_changes() * MIN_PER_TEMP_CHANGE

    def run_plan(self) -> list[tuple[float, list[tuple[str, list[str]]]]]:
        used = self.used()
        return [(t, [(c, used[c]) for c in self.condition_names
                     if c in used and self.condition(c).temp == t])
                for t in self.temp_order()]

    # ------------------------------------------------------------ validation
    def validate(self) -> list[Message]:
        msgs: list[Message] = []
        if not self.tests:
            msgs.append(Message("error", "Sequence has no tests"))
        if not self.conditions:
            msgs.append(Message("error", "Sequence has no conditions"))
        for t in self.tests:
            if not self.conditions_for(t):
                msgs.append(Message("error", f"{t.name} runs at no condition"))
            if not self.splits_for(t):
                msgs.append(Message("error", f"{t.name} has no splits selected"))
        for i, r in enumerate(self.rules, 1):
            target = self.tags if r.kind == "tag" else self.test_names
            if r.value not in target:
                msgs.append(Message("warn", f"Rule {i} matches no {r.kind} named {r.value}"))
        if not any(m.level == "error" for m in msgs):
            msgs.append(Message("ok", "All tests have at least one condition and one split"))
        msgs.append(Message("ok", "Rail values within DUT limits"))
        if self.overrides:
            where = ", ".join(f"{t} @ {c}" for t, c in self.overrides)
            n = len(self.overrides)
            msgs.append(Message("warn", f"{n} manual override{'s differ' if n > 1 else ' differs'} from rules ({where})"))
        idle = [f"{t} @ {c}" for (t, c) in self.cell_settings
                if t in self.test_names and not self.runs_at(self.test(t), c)]
        if idle:
            msgs.append(Message("warn", f"Custom settings on cell{'s' if len(idle) > 1 else ''} that don't run: "
                                        + ", ".join(idle)))
        for test, temp, names in self.temperature_conflicts():
            msgs.append(Message("warn", f"Resolve before release: {test} differs between {', '.join(names)} "
                                        f"(all {fmt_num(temp)} °C). The runner picks conditions by temperature alone, "
                                        "so the XML runs it at all of them"))
        if not float(self.defaults["dut_position"]).is_integer():
            msgs.append(Message("error", f"DUT position must be a whole number, not {fmt_num(self.defaults['dut_position'])}"))
        if not self.release_dir.strip():
            msgs.append(Message("warn", "No release folder set (release_dir): the runner looks for the test "
                                        "instances there"))
        unused = [c for c in self.condition_names if c not in self.used()]
        if unused:
            msgs.append(Message("info", f"Unused condition{'s' if len(unused) > 1 else ''}: {', '.join(unused)}"))
        return msgs

    def has_errors(self) -> bool:
        return any(m.level == "error" for m in self.validate())

    # ------------------------------------------------------------ XML
    # The runner's file, as TestSequenceLibrary.xsd (v1.2) defines it, written by the shared test_sequence library
    # (the same writer the Debug Harness uses; it refuses anything the schema doesn't accept). How the editor's
    # model maps onto it:
    #   conditions used by any test -> the env-preset table (soak in minutes, as the runner reads it)
    #   a test's conditions         -> Exclude: the temperatures it doesn't run at. The runner excludes by
    #                                  Temperature alone (Resolve before release: see temperature_conflicts)
    #   a test's splits             -> IncludeSplitList, e.g. "A,C,E" (the runner doesn't apply it yet)
    #   cell settings               -> TestInstanceOverrides <prop name="SECTION.name">; a test whose cells differ
    #                                  is written as one instance per set of settings, each excluding the others'
    #                                  temperatures
    def _used_conditions(self) -> list[Condition]:
        used = self.used()
        return [c for c in self.conditions if c.name in used]

    def temperature_conflicts(self) -> list[tuple[str, float, list[str]]]:
        """(test, temperature, condition names) where a test's conditions or cell settings differ between conditions
        of one temperature: the runner can't tell those apart. Resolve before release."""
        out = []
        by_temp: dict[float, list[str]] = {}
        for c in self._used_conditions():
            by_temp.setdefault(c.temp, []).append(c.name)
        for test in self.tests:
            conds = set(self.conditions_for(test))
            if not conds:
                continue
            for temp, names in by_temp.items():
                if len(names) < 2:
                    continue
                runs = [n in conds for n in names]
                settings = {repr(sorted(self.cell_settings.get((test.name, n), {}).items())) for n in names if n in conds}
                if any(runs) and (not all(runs) or len(settings) > 1):
                    out.append((test.name, temp, names))
        return out

    def to_model(self) -> ts.ArrayOfTestSequence:
        used = self._used_conditions()
        all_temps = list(dict.fromkeys(c.temp for c in used))
        instances = []
        for test in self.tests:
            conds, splits = self.conditions_for(test), self.splits_for(test)
            if not conds or not splits:
                continue
            groups: dict[str, list[str]] = {}   # one instance per distinct set of cell settings
            for c in conds:
                groups.setdefault(repr(sorted(self.cell_settings.get((test.name, c), {}).items())), []).append(c)
            for names in groups.values():
                temps = {self.condition(n).temp for n in names}
                excluded = [{"Temperature": _json_num(x)} for x in all_temps if x not in temps]
                settings = self.cell_settings.get((test.name, names[0]), {})
                overrides = tuple(ts.OverrideProp(self._prop_path(test, k), fmt_value(v)) for k, v in settings.items())
                instances.append(ts.TestInstance(
                    group_name=test.tag, name=test.name, test_type="FrameworkTest", selected=True,
                    description=test.description,
                    deprecated_lists=(("IncludeSplitList", ",".join(sorted(splits))),),
                    exclude=json.dumps(excluded) if excluded else None,
                    overrides=overrides or None))
        header = ",".join(["Temperature", "Soak Time", *self.rails])
        rows = [",".join([fmt_num(c.temp), _minutes(self.value(c, "soak_s")),
                          *(fmt_num(self.value(c, r)) for r in self.rails)]) for c in used]
        table = "\n".join([header, *rows])
        sequence = ts.TestSequence(
            name=self.name, dut_position=int(self.defaults["dut_position"]), dut_enabled=True,
            groups=(ts.TestGroup(self.name, tuple(instances), selected=True),),
            conditions=ts.Conditions(ts.EnvPreset(self.name, f"\n{table}\n"), self.release_dir))
        return ts.ArrayOfTestSequence((sequence,))

    @staticmethod
    def _prop_path(test: Test, name: str) -> str:
        prop = next((p for p in test.props if p.name == name), None)
        return f"{prop.section}.{name}" if prop else name

    def to_xml(self) -> str:
        """The runner's XML file. Raises ValueError if it can't be written: text XML can't hold (control
        characters), or test_sequence's SequenceFileError if the schema wouldn't accept it."""
        return sequence_to_xml(self.to_model()).decode("utf-8")

    # ------------------------------------------------------------ YAML
    def to_dict(self) -> dict:
        d: dict = {
            "name": self.name,
            "rails": list(self.rails),
            "defaults": {k: self.defaults[k] for k in self.default_keys},
            "conditions": [{"name": c.name, "temp": c.temp, **({"sweep": c.sweep} if c.sweep else {}),
                            **dict(self.ordered_overrides(c))}
                           for c in self.conditions],
            "tests": [{"name": t.name, "tag": t.tag, **({"description": t.description} if t.description else {}),
                       "properties": [{"section": p.section, "name": p.name, "default": p.default} for p in t.props]}
                      for t in self.tests],
            "rules": [{r.kind: r.value, "at": r.at, "splits": "".join(sorted(r.splits))} for r in self.rules],
        }
        if self.release_dir:
            d["release_dir"] = self.release_dir
        if self.overrides:
            d["overrides"] = [{"test": t, "condition": c, "run": v} for (t, c), v in self.overrides.items()]
        if self.split_overrides:
            d["split_overrides"] = {t: "".join(sorted(s)) for t, s in self.split_overrides.items()}
        if self.sweeps:
            d["sweeps"] = [{"id": sw.id, "start": sw.start, "end": sw.end, "step": sw.step,
                            **({"prefix": sw.prefix} if sw.prefix else {}),
                            **({"overrides": dict(sw.overrides)} if sw.overrides else {})}
                           for sw in self.sweeps]
        if self.cell_settings:
            d["cell_settings"] = [{"test": t, "condition": c, "values": dict(v)}
                                  for (t, c), v in self.cell_settings.items()]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> Sequence:
        raw_defaults = d.get("defaults") or {}
        # Files saved before rails were configurable have no "rails" list: use their default keys.
        rails = [str(r) for r in d.get("rails") or [k for k in raw_defaults if k not in FIXED_KEYS]]
        rails = rails or list(DEFAULT_RAILS)
        defaults = {k: raw_defaults.get(k, SAMPLE_DEFAULTS.get(k, 0.0)) for k in [*FIXED_KEYS, *rails]}
        conds = []
        for c in d.get("conditions", []):
            c = dict(c)
            name, temp, sweep = str(c.pop("name")), float(c.pop("temp")), str(c.pop("sweep", ""))
            conds.append(Condition(name, temp, {k: float(v) for k, v in c.items()}, sweep=sweep))
        tests = [Test(str(t["name"]), str(t["tag"]), str(t.get("description", "")),
                      [PropDef(str(p["section"]), str(p["name"]), p["default"]) for p in t["properties"]]
                      if "properties" in t else sample_props())
                 for t in d.get("tests", [])]
        rules = []
        for r in d.get("rules", []):
            kind = "tag" if "tag" in r else "test"
            rules.append(Rule(kind, str(r[kind]), r.get("at", ALL), list(str(r.get("splits", "A")))))
        seq = cls(str(d.get("name", "Untitled")), defaults, conds, tests, rules, rails=rails,
                  release_dir=str(d.get("release_dir") or ""))
        seq.sort_conditions()
        for o in d.get("overrides", []) or []:
            seq.overrides[(o["test"], o["condition"])] = bool(o["run"])
        for t, s in (d.get("split_overrides") or {}).items():
            seq.split_overrides[t] = set(str(s))
        for sw in d.get("sweeps") or []:
            seq.sweeps.append(Sweep(str(sw["id"]), float(sw["start"]), float(sw["end"]), float(sw["step"]),
                                    str(sw.get("prefix", "")),
                                    {k: float(v) for k, v in (sw.get("overrides") or {}).items()}))
        for cs in d.get("cell_settings") or []:
            seq.cell_settings[(cs["test"], cs["condition"])] = dict(cs["values"])
        return seq

    def save(self, path: str | Path) -> Path:
        """Write <name>.yaml (source) and <name>.xml (generated) side by side."""
        path = Path(path).with_suffix(".yaml")
        xml = self.to_xml()   # first: if it can't be written (ValueError), neither file is touched
        path.write_text(yaml.safe_dump(self.to_dict(), sort_keys=False, allow_unicode=True), encoding="utf-8")
        path.with_suffix(".xml").write_text(xml, encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: str | Path) -> Sequence:
        return cls.from_dict(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})


SAMPLE_DEFAULTS: dict[str, float] = {
    "soak_s": 300, "dut_position": 1,
    "VDD_DIG": 1.8, "VDD_VREG": 3.0, "VDD_IO": 3.3, "VDD_PA": 3.3, "VDD_RF": 3.3, "VDD_ANA": 3.3,
    "VDD_DEC": 0.0,
}


_RANGE = re.compile(r"^(-?\d+(?:\.\d+)?)\.\.(-?\d+(?:\.\d+)?)$")
_CMP = re.compile(r"^(<=|>=|<|>)(-?\d+(?:\.\d+)?)$")


def _temp_filter(term: str):
    """A predicate on temperature for "a..b", ">x", "<=x" or a bare number; else None."""
    t = term.replace("°C", "").replace("°", "").rstrip("Cc")
    if m := _RANGE.match(t):
        lo, hi = sorted((float(m[1]), float(m[2])))
        return lambda v: lo <= v <= hi
    if m := _CMP.match(t):
        x = float(m[2])
        return {"<": lambda v: v < x, ">": lambda v: v > x,
                "<=": lambda v: v <= x, ">=": lambda v: v >= x}[m[1]]
    try:
        x = float(t)
    except ValueError:
        return None
    return lambda v: v == x


def sample_props() -> list[PropDef]:
    """Sample properties, shaped like the old Test Executor's TEST_PROPERTIES / MEAS_SETTINGS."""
    return [
        PropDef("TEST_PROPERTIES", "PowerSupply", "QuadRole"),
        PropDef("TEST_PROPERTIES", "supply_voltage_list", [3.0, 3.1, 3.0]),
        PropDef("TEST_PROPERTIES", "trim_list", ["trim1", "trim2", "trim3"]),
        PropDef("TEST_PROPERTIES", "volt_trim_dict", {"trim1": 3.0, "trim2": 3.1, "trim3": 3.5}),
        PropDef("TEST_PROPERTIES", "vsm_switch", "SWITCH_NAME"),
        PropDef("MEAS_SETTINGS", "averaging", 4),
        PropDef("MEAS_SETTINGS", "rbw_khz", 100.0),
        PropDef("MEAS_SETTINGS", "ref_level_dbm", -20.0),
    ]


def sample_sequence() -> Sequence:
    seq = Sequence(
        name="Debug_Sequence",
        defaults=dict(SAMPLE_DEFAULTS),
        conditions=[
            Condition("rt", 25),
            Condition("cold", -40),
            Condition("hot", 85),
            Condition("hot_low_io", 85, {"VDD_IO": 3.0}),
        ],
        tests=[
            Test("rx_sens", "rx", "RX sensitivity", sample_props()),
            Test("rx_blocking", "rx", "RX blocking", sample_props()),
            Test("tx_power", "tx", "TX output power", sample_props()),
            Test("tx_harmonics", "tx", "TX harmonics", sample_props()),
            Test("sleep_current", "power", "EM2 sleep current", sample_props()),
            Test("active_current", "power", "Active current", sample_props()),
            Test("debug_smoke", "debug", "Debug Test", sample_props()),
        ],
        rules=[
            Rule("tag", "rx", ALL, SPLITS[:]),
            Rule("tag", "power", ["rt", "hot_low_io"], ["A"]),
            Rule("test", "debug_smoke", ["rt"], ["A"]),
            Rule("tag", "tx", ["rt", "cold", "hot"], ["A", "C", "E"]),
        ],
    )
    seq.sort_conditions()
    return seq


def _json_num(v: float) -> int | float:
    """25 rather than 25.0 in Exclude, as the schema's example writes it."""
    return int(v) if float(v).is_integer() else v


def _minutes(seconds: float) -> str:
    """A soak in the env-preset's minutes, exactly: 300 -> "5", 100 -> "1.6666666666666667"."""
    m = seconds / 60
    return fmt_num(m) if float(m).is_integer() else repr(float(m))
