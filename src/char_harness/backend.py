"""Bridge between the editor's layers and QML: the only Qt code besides app.py.

QML reads everything through properties (all notify on `changed`) and edits through slots. User-facing results go
out through the `message` signal. Below it, in plain Python:
  model.py     the planning model (conditions, tests, rules, coverage, settings)
  document.py  the file: the framework's XML plus the .plan.json sidecar, through the shared test_sequence library
  workspace.py the station's instances and their inputs, through the harness API's WorkspacePort
"""
from __future__ import annotations

from pathlib import Path

from PyQt5.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import QFileDialog

from harness_api import WorkspacePort
from harness_api.demo import DemoWorkspace

from . import document
from .model import (ALL, SPLITS, SWEEP_REF, Condition, Message, Rule, Sequence, fmt, fmt_num, label,
                    sample_sequence, short_label, splits_label, unit)
from .workspace import WorkspaceService

# Coverage header layout: how many key/value columns a condition's overrides use,
# and how wide that condition's column is (in multiples of Theme.condCol).
def header_grid(n_overrides: int) -> tuple[int, float]:
    if n_overrides <= 4:
        return 1, 1.0
    if n_overrides <= 8:
        return 2, 1.8
    return 3, 2.6


class Backend(QObject):
    changed = pyqtSignal()
    message = pyqtSignal(str)

    def __init__(self, seq: Sequence | None = None, path: Path | None = None,
                 workspace: WorkspacePort | None = None):
        super().__init__()
        # The station's workspace; the in-memory demo one until protocol 3's client exists
        self._workspace = WorkspaceService(workspace or DemoWorkspace())
        self._seq = seq or sample_sequence()
        self._path = path
        self._startup = ""
        self._selected = self._first_card()
        self._tag_filter = "All"
        self._sel: list[tuple[str, str]] = []      # selected coverage cells (test, condition)
        self._search = ""                          # coverage matrix search text
        self._anchor: tuple[str, str] | None = None  # where a Shift-click range starts
        self._dirty = False
        self._workspace.refresh().then(lambda _: self.changed.emit(), lambda _: self.changed.emit())
        self._load_inputs()

    # ------------------------------------------------------------ helpers
    @property
    def seq(self) -> Sequence:
        return self._seq

    def _touch(self) -> None:
        self._dirty = True
        self.changed.emit()

    def _try(self, fn, *args) -> bool:
        try:
            fn(*args)
        except (ValueError, KeyError, StopIteration) as e:
            self.message.emit(str(e) or "That didn't work")
            return False
        self._touch()
        return True

    def _set_sequence(self, seq: Sequence, path: Path | None) -> None:
        self._seq, self._path = seq, path
        self._selected = self._first_card()
        self._tag_filter = "All"
        self._sel: list[tuple[str, str]] = []      # selected coverage cells (test, condition)
        self._search = ""                          # coverage matrix search text
        self._anchor: tuple[str, str] | None = None  # where a Shift-click range starts
        self._dirty = False
        self._load_inputs()
        self.changed.emit()

    def _load_inputs(self) -> None:
        """Each test's inputs come from its instance file in the workspace (C-7)."""
        self._workspace.load_inputs(self._seq, self.changed.emit)

    def _messages(self) -> list[Message]:
        """Every check: planning (model), the file it would write (document), and the workspace."""
        return self._seq.validate() + document.issues(self._seq) + self._workspace.issues(self._seq)

    def _has_errors(self) -> bool:
        return any(m.level == "error" for m in self._messages())

    # ------------------------------------------------------------ header
    @pyqtProperty(str, notify=changed)
    def sequenceName(self):
        return self._seq.name

    @pyqtProperty(str, notify=changed)
    def filePath(self):
        return str(self._path) if self._path else "Not saved yet"

    @pyqtProperty(str, notify=changed)
    def startupInfo(self):
        return self._startup

    def setStartupInfo(self, text: str) -> None:
        self._startup = text
        self.changed.emit()

    @pyqtProperty(bool, notify=changed)
    def dirty(self):
        return self._dirty

    @pyqtProperty(str, notify=changed)
    def statusText(self):
        msgs = self._messages()
        errs = sum(m.level == "error" for m in msgs)
        warns = sum(m.level == "warn" for m in msgs)
        if errs:
            return f"✕ {errs} error{'s' if errs > 1 else ''}"
        return "✓ Valid" + (f" · {warns} warning{'s' if warns > 1 else ''}" if warns else "")

    @pyqtProperty(bool, notify=changed)
    def hasErrors(self):
        return self._has_errors()

    # ------------------------------------------------------------ lists for dialogs
    @pyqtProperty("QVariantList", notify=changed)
    def conditionNames(self):
        return self._seq.condition_names

    @pyqtProperty("QVariantList", notify=changed)
    def conditionChoices(self):
        """Conditions for pickers: id is what rules store, label is what people see."""
        sweeps = [{"id": SWEEP_REF + sw.id, "label": f"{sw.title} {sw.range_text} (whole sweep)"}
                  for sw in self._seq.sweeps]
        return sweeps + [{"id": c.name, "label": c.display} for c in self._seq.conditions]

    @pyqtProperty("QVariantList", notify=changed)
    def testNames(self):
        return self._seq.test_names

    @pyqtProperty("QVariantList", notify=changed)
    def instanceChoices(self):
        """Workspace instances not yet in the sequence, for the Add test dialog (C-1)."""
        taken = set(self._seq.test_names)
        return [{"name": s.name, "testClass": s.test_class, "description": s.description}
                for s in self._workspace.instances if s.name not in taken]

    @pyqtProperty(str, notify=changed)
    def workspaceRoot(self):
        ws = self._workspace.workspace
        return ws.root if ws else ""

    @pyqtProperty("QVariantList", notify=changed)
    def tagNames(self):
        return self._seq.tags

    @pyqtProperty("QVariantList", constant=True)
    def splitLetters(self):
        return SPLITS

    @pyqtProperty("QVariantList", notify=changed)
    def railNames(self):
        return list(self._seq.rails)

    @pyqtProperty("QVariantList", notify=changed)
    def overrideFields(self):
        """Fields for the condition dialog: soak plus every rail, with units in the label."""
        return [{"key": k, "label": f"{label(k)} ({unit(k)})"} for k in self._seq.override_keys]

    # ------------------------------------------------------------ defaults
    @pyqtProperty("QVariantList", notify=changed)
    def defaults(self):
        return [{"key": k, "label": label(k), "value": fmt_num(self._seq.defaults[k]), "unit": unit(k)}
                for k in self._seq.default_keys]

    @pyqtSlot(str, str)
    def setDefault(self, key, text):
        if fmt_num(self._seq.defaults[key]) == text.strip():
            return
        if not self._try(self._seq.set_default, key, text):
            self.changed.emit()  # restore field text

    @pyqtProperty(str, notify=changed)
    def releaseDir(self):
        return self._seq.release_dir

    @pyqtSlot(str)
    def setReleaseDir(self, text):
        text = text.strip()
        if text != self._seq.release_dir:
            self._seq.release_dir = text
            self._touch()

    @pyqtSlot()
    def browseReleaseDir(self):
        path = QFileDialog.getExistingDirectory(None, "Release folder", self._seq.release_dir)
        if path:
            self.setReleaseDir(path)


    # ------------------------------------------------------------ conditions
    @pyqtProperty("QVariantList", notify=changed)
    def conditions(self):
        """Condition cards. A sweep is one card (id "sweep:<id>") at its lowest temperature."""
        out, seen = [], set()
        sweep_ids = {sw.id for sw in self._seq.sweeps}
        for c in self._seq.conditions:
            chips = [f"{short_label(k)} {fmt(k, v)}" for k, v in self._seq.ordered_overrides(c)]
            if c.sweep in sweep_ids:
                if c.sweep in seen:
                    continue
                seen.add(c.sweep)
                sw, n = self._seq.sweep(c.sweep), len(self._seq.members(c.sweep))
                card = SWEEP_REF + sw.id
                out.append({"name": card, "label": sw.title, "isSweep": True,
                            "temp": f"{sw.range_text} · {n} temps", "overrides": chips,
                            "selected": card == self._selected})
            else:
                out.append({"name": c.name, "label": c.name if c.labeled else "", "isSweep": False,
                            "temp": f"{fmt_num(c.temp)} °C", "overrides": chips,
                            "selected": c.name == self._selected})
        return out

    def _first_card(self) -> str:
        """Id of the first condition card (a sweep's card id if it starts with a sweep)."""
        if not self._seq.conditions:
            return ""
        c = self._seq.conditions[0]
        return SWEEP_REF + c.sweep if c.sweep in {sw.id for sw in self._seq.sweeps} else c.name

    def _sweep_of(self, card: str):
        """The Sweep for a card id like "sweep:s1", or None for a plain condition."""
        if card.startswith(SWEEP_REF):
            try:
                return self._seq.sweep(card[len(SWEEP_REF):])
            except ValueError:
                return None
        return None

    @pyqtProperty(bool, notify=changed)
    def selectedIsSweep(self):
        return self._sweep_of(self._selected) is not None

    @pyqtProperty(str, notify=changed)
    def selectedCondition(self):
        return self._selected

    @pyqtProperty(str, notify=changed)
    def selectedConditionLabel(self):
        return self._cond_display(self._selected)

    @pyqtProperty("QVariantList", notify=changed)
    def conditionDetail(self):
        if not self._selected:
            return []
        sw = self._sweep_of(self._selected)
        if sw:
            members = self._seq.members(sw.id)
            if not members:
                return []
            c = members[0]
            rows = [{"key": "From", "value": f"{fmt_num(sw.start)} °C", "override": True},
                    {"key": "To", "value": f"{fmt_num(sw.end)} °C", "override": True},
                    {"key": "Step", "value": f"{fmt_num(sw.step)} °C", "override": True},
                    {"key": "Temperatures", "value": str(len(members)), "override": True}]
        elif self._selected in self._seq.condition_names:
            c = self._seq.condition(self._selected)
            rows = [{"key": "Temperature", "value": f"{fmt_num(c.temp)} °C", "override": True}]
        else:
            return []
        for k in self._seq.override_keys:
            v = fmt(k, self._seq.value(c, k))
            rows.append({"key": label(k), "value": v if k in c.overrides else v + " (default)",
                         "override": k in c.overrides})
        return rows

    @pyqtSlot(str)
    def selectCondition(self, name):
        self._selected = name
        self.changed.emit()

    @pyqtSlot(str, result="QVariantMap")
    def conditionForEdit(self, name):
        """Values to prefill the condition dialog. Empty name → blank form."""
        if not name:
            return {"mode": "single", "name": "", "temp": "", **{k: "" for k in self._seq.override_keys}}
        sw = self._sweep_of(name)
        if sw:
            d = {"mode": "sweep", "start": fmt_num(sw.start), "end": fmt_num(sw.end),
                 "step": fmt_num(sw.step), "prefix": sw.prefix}
            for k in self._seq.override_keys:
                d[k] = fmt_num(sw.overrides[k]) if k in sw.overrides else ""
            return d
        c = self._seq.condition(name)
        # unlabeled conditions edit with a blank name, so changing the temperature renames them
        d = {"mode": "single", "name": c.name if c.labeled else "", "temp": fmt_num(c.temp)}
        for k in self._seq.override_keys:
            d[k] = fmt_num(c.overrides[k]) if k in c.overrides else ""
        return d

    @pyqtSlot("QVariantMap", str, result=bool)
    def saveCondition(self, data, original):
        """Add (original == "") or update a condition. Blank override fields mean 'use default'."""
        try:
            temp = float(str(data.get("temp", "")).strip())
        except ValueError:
            self.message.emit("Temperature must be a number")
            return False
        ov = {}
        for k in self._seq.override_keys:
            s = str(data.get(k, "")).strip()
            if s:
                try:
                    ov[k] = float(s)
                except ValueError:
                    self.message.emit(f"{label(k)} must be a number")
                    return False
        cond = Condition(str(data.get("name", "")), temp, ov)
        ok = self._try(self._seq.upsert_condition, cond, original or None)
        if ok:
            self._selected = cond.name
            self.message.emit(f"Condition {cond.name} {'updated' if original else 'added'}")
            self.changed.emit()
        return ok

    def _parse_overrides(self, data) -> dict[str, float] | None:
        ov = {}
        for k in self._seq.override_keys:
            text = str(data.get(k, "")).strip()
            if text:
                try:
                    ov[k] = float(text)
                except ValueError:
                    self.message.emit(f"{label(k)} must be a number")
                    return None
        return ov

    @staticmethod
    def _sweep_numbers(start, end, step) -> tuple[float, float, float]:
        names = ("Start", "End", "Step")
        out = []
        for n, v in zip(names, (start, end, step)):
            try:
                out.append(float(str(v).strip()))
            except ValueError:
                raise ValueError(f"{n} temperature must be a number" if n != "Step" else "Step must be a number") from None
        return tuple(out)

    @pyqtSlot(str, str, str, result="QVariantMap")
    def sweepPreview(self, start, end, step):
        """What a sweep would create: {ok, title, temps}. title is the count (or the
        problem); temps is the full temperature list, which the dialog wraps."""
        if not (str(start).strip() and str(end).strip() and str(step).strip()):
            return {"ok": True, "title": "Enter start, end and step to see the temperatures", "temps": ""}
        try:
            temps = self._seq.sweep_temps(*self._sweep_numbers(start, end, step))
        except ValueError as e:
            return {"ok": False, "title": str(e), "temps": ""}
        n = len(temps)
        return {"ok": True, "title": f"{n} condition{'s' if n != 1 else ''}",
                "temps": ", ".join(fmt_num(t) for t in temps) + "\u00a0°C"}  # nbsp: unit never wraps alone

    @pyqtSlot("QVariantMap", result=bool)
    def addSweep(self, data):
        return self.saveSweep(data, "")

    @pyqtSlot("QVariantMap", str, result=bool)
    def saveSweep(self, data, original):
        """Add (original == "") or edit (original = "sweep:<id>") a temperature sweep.
        data: start, end, step, prefix and one entry per override field."""
        try:
            start, end, step = self._sweep_numbers(data.get("start", ""), data.get("end", ""), data.get("step", ""))
        except ValueError as e:
            self.message.emit(str(e))
            return False
        ov = self._parse_overrides(data)
        if ov is None:
            return False
        sw = self._sweep_of(original) if original else None
        try:
            if sw:
                names = self._seq.update_sweep(sw.id, start, end, step, ov, str(data.get("prefix", "")))
                card = original
            else:
                names = self._seq.add_sweep(start, end, step, ov, str(data.get("prefix", "")))
                card = SWEEP_REF + self._seq.sweeps[-1].id
        except (ValueError, KeyError) as e:
            self.message.emit(str(e))
            return False
        self._selected = card
        self._touch()
        n = len(names)
        self.message.emit(f"Sweep {'updated' if sw else 'added'}: {n} temperature{'s' if n != 1 else ''}")
        return True

    @pyqtSlot(str)
    def ungroupSweep(self, card):
        sw = self._sweep_of(card)
        if not sw:
            return
        names = self._seq.ungroup_sweep(sw.id)
        self._selected = names[0] if names else self._first_card()
        self._touch()
        self.message.emit(f"Ungrouped into {len(names)} separate conditions")

    @pyqtSlot(str)
    def removeCondition(self, name):
        sw = self._sweep_of(name)
        if sw:
            n = len(self._seq.members(sw.id))
            ok = self._try(self._seq.remove_sweep, sw.id)
            text = f"Removed the sweep ({n} temperatures)"
        else:
            label_ = self._cond_display(name)
            ok = self._try(self._seq.remove_condition, name)
            text = f"Removed condition {label_}"
        if ok:
            self._selected = self._first_card()
            self.message.emit(text)
            self.changed.emit()

    # ------------------------------------------------------------ tests
    @pyqtSlot(str, str, str, result=bool)
    def addTest(self, name, tag, description):
        name = name.strip()
        summary = self._workspace.summary(name)
        if summary is None:
            self.message.emit(f"{name} isn't in the workspace" if name else "Choose a test instance")
            return False
        ok = self._try(self._seq.add_test, name, tag, description.strip() or summary.description)
        if ok:
            def arrived(props) -> None:
                if name in self._seq.test_names:
                    self._seq.test(name).props = props
                    self.changed.emit()
            self._workspace.inputs(name).then(arrived)
            self.message.emit(f"Added {name.strip()}"
                              + ("" if self._seq.rule_conditions(self._seq.test(name.strip()))
                                 else " — no rule covers it yet; add one or tick cells"))
        return ok

    @pyqtSlot(str)
    def removeTest(self, name):
        if self._try(self._seq.remove_test, name):
            self.message.emit(f"Removed {name}")

    # ------------------------------------------------------------ rules
    @pyqtProperty("QVariantList", notify=changed)
    def rules(self):
        return [{"index": i, "match": f"{r.kind}: {r.value}",
                 "conds": ["all conditions"] if r.at == ALL else [self._cond_display(c) for c in r.at],
                 "splits": splits_label(r.splits)}
                for i, r in enumerate(self._seq.rules)]

    @pyqtSlot(int, result="QVariantMap")
    def ruleForEdit(self, index):
        """Values to prefill the rule dialog. index < 0 → blank form for a new rule."""
        if index < 0 or index >= len(self._seq.rules):
            return {"kind": "tag", "value": "", "all": True, "conditions": [], "splits": ["A"]}
        r = self._seq.rules[index]
        return {"kind": r.kind, "value": r.value, "all": r.at == ALL,
                "conditions": [] if r.at == ALL else list(r.at), "splits": sorted(r.splits)}

    @pyqtSlot("QVariantMap", int, result=bool)
    def saveRule(self, data, index):
        """Add (index < 0) or replace the rule at index."""
        at = ALL if data.get("all") else [c for c in data.get("conditions", [])]
        rule = Rule(str(data.get("kind", "tag")), str(data.get("value", "")).strip(),
                    at, [s for s in data.get("splits", [])])
        if index < 0:
            ok = self._try(self._seq.add_rule, rule)
        else:
            ok = self._try(self._seq.update_rule, index, rule)
        if ok:
            self.message.emit(f"Rule {'updated' if index >= 0 else 'added'}: {rule.kind} {rule.value}")
        return ok

    @pyqtSlot(int)
    def removeRule(self, index):
        self._try(self._seq.remove_rule, index)

    # ------------------------------------------------------------ coverage
    @pyqtProperty("QVariantList", notify=changed)
    def tags(self):
        return ["All", *self._seq.tags]

    @pyqtProperty(str, notify=changed)
    def tagFilter(self):
        return self._tag_filter

    @pyqtSlot(str)
    def setTagFilter(self, tag):
        self._tag_filter = tag
        self.changed.emit()

    # ------------------------------------------------------------ coverage search
    def _cond_display(self, name: str) -> str:
        sw = self._sweep_of(name)
        if sw:
            return f"{sw.title} {sw.range_text}"
        return self._seq.condition(name).display if name in self._seq.condition_names else name

    def _filtered(self) -> tuple[list, list]:
        """(tests, conditions) visible in the matrix after the tag filter and search."""
        tests, conds, _ = self._seq.search(self._search)
        keep_t, keep_c = set(tests), set(conds)
        return ([t for t in self._seq.tests if t.name in keep_t and self._tag_filter in ("All", t.tag)],
                [c for c in self._seq.conditions if c.name in keep_c])

    @pyqtProperty(str, notify=changed)
    def coverageSearch(self):
        return self._search

    @pyqtSlot(str)
    def setCoverageSearch(self, text):
        if text != self._search:
            self._search = text
            self.changed.emit()

    @pyqtProperty(str, notify=changed)
    def coverageInfo(self):
        """'7 tests', or what the search/tag filter is showing."""
        tests, conds = self._filtered()
        nt, nc = len(self._seq.tests), len(self._seq.conditions)
        if not self._search.strip() and self._tag_filter == "All":
            return f"{nt} test{'s' if nt != 1 else ''}"
        return f"{len(tests)} of {nt} tests · {len(conds)} of {nc} conditions"

    @pyqtProperty(str, notify=changed)
    def coverageEmpty(self):
        """Message for an empty matrix, or "" when there's something to show."""
        tests, conds = self._filtered()
        if not self._seq.tests:
            return "No tests. Use + Add test to put tests in this sequence."
        unmatched = self._seq.search(self._search)[2]
        if unmatched:
            return f"Nothing matches “{' '.join(unmatched)}”. Search test names, tags, condition labels or temperatures (e.g. 85, -30..0, >50)."
        if not tests or not conds:
            return "No tests and conditions match this search."
        return ""

    @pyqtProperty("QVariantList", notify=changed)
    def coverageHeader(self):
        out = []
        for c in self._filtered()[1]:
            ovr = [{"key": short_label(k), "value": fmt(k, v)} for k, v in self._seq.ordered_overrides(c)]
            cols, span = header_grid(len(ovr))
            out.append({"name": c.name, "label": c.name if c.labeled else "",
                        "temp": f"{fmt_num(c.temp)} °C", "ovr": ovr,
                        "gridCols": cols, "span": span,
                        "colSelected": any(sc == c.name for _, sc in self._selection())})
        return out

    @pyqtProperty("QVariantList", notify=changed)
    def coverage(self):
        rows = []
        tests, conds = self._filtered()
        if not conds:
            return []
        for t in tests:
            splits = self._seq.splits_for(t)
            sel = set(self._selection())
            rows.append({
                "name": t.name, "tag": t.tag,
                "rowSelected": any(st == t.name for st, _ in sel),
                "cells": [{"cond": c.name, "state": self._seq.cell_state(t, c.name),
                           "span": header_grid(len(c.overrides))[1],
                           "selected": (t.name, c.name) in sel,
                           "custom": self._seq.has_cell_settings(t.name, c.name)}
                          for c in conds],
                "splits": [{"letter": s, "active": s in splits} for s in SPLITS],
            })
        return rows

    # ------------------------------------------------------------ cell selection + settings
    def _selection(self) -> list[tuple[str, str]]:
        """Selected cells that still exist (tests/conditions may have been removed)."""
        tests, conds = set(self._seq.test_names), set(self._seq.condition_names)
        return [(t, c) for t, c in self._sel if t in tests and c in conds]

    def _visible_tests(self) -> list[str]:
        return [t.name for t in self._filtered()[0]]

    @pyqtSlot(str, str, str)
    def selectCell(self, test, cond, mode):
        """mode: "replace" (click), "toggle" (Ctrl-click), "range" (Shift-click)."""
        cell = (test, cond)
        sel = self._selection()
        if mode == "toggle":
            self._sel = [c for c in sel if c != cell] if cell in sel else [*sel, cell]
            self._anchor = cell
        elif mode == "range" and self._anchor in sel:
            tests, conds = self._visible_tests(), [c.name for c in self._filtered()[1]]
            (t0, c0), (t1, c1) = self._anchor, cell
            if t0 in tests and t1 in tests and c0 in conds and c1 in conds:
                ti = sorted((tests.index(t0), tests.index(t1)))
                ci = sorted((conds.index(c0), conds.index(c1)))
                block = [(t, c) for t in tests[ti[0]:ti[1] + 1] for c in conds[ci[0]:ci[1] + 1]]
                self._sel = [c for c in sel if c not in block] + block
        else:
            self._sel, self._anchor = [cell], cell
        self.changed.emit()

    @pyqtSlot()
    def clearSelection(self):
        self._sel, self._anchor = [], None
        self.changed.emit()

    @pyqtProperty("QVariantMap", notify=changed)
    def cellPanel(self):
        """Everything the Cell settings panel shows for the current selection."""
        sel = self._selection()
        if not sel:
            return {"empty": True, "title": "", "subtitle": "", "idle": "", "sections": [], "rowLabel": ""}
        tests = list(dict.fromkeys(t for t, _ in sel))
        if len(sel) == 1:
            t, c = sel[0]
            cond = self._seq.condition(c)
            title = f"{t}  @  {cond.display}"
            subtitle = (f"{fmt_num(cond.temp)} °C · " if cond.labeled else "") + (
                f"runs on splits {splits_label(sorted(self._seq.splits_for(self._seq.test(t))))}"
                if self._seq.runs_at(self._seq.test(t), c) else "not run here")
        else:
            conds = list(dict.fromkeys(self._cond_display(c) for _, c in sel))
            title = f"{len(sel)} cells selected"
            subtitle = (f"{', '.join(tests[:3])}{' …' if len(tests) > 3 else ''}  ×  "
                        f"{', '.join(conds[:3])}{' …' if len(conds) > 3 else ''}")
        idle = [f"{t} @ {self._cond_display(c)}" for t, c in sel if not self._seq.runs_at(self._seq.test(t), c)]
        idle_text = ""
        if idle:
            idle_text = (f"{idle[0]} doesn't run — these settings won't be used" if len(idle) == 1
                         else f"{len(idle)} of these cells don't run — settings there won't be used")

        # properties every selected test has, in the first test's order
        common = [p for p in self._seq.test(tests[0]).props
                  if all(any(q.path == p.path for q in self._seq.test(t).props) for t in tests[1:])]
        sections: dict[str, list] = {}
        for p in common:
            values = [self._seq.cell_value(t, c, p.path) for t, c in sel]
            mixed = any(v != values[0] for v in values[1:])
            sections.setdefault(p.section, []).append({
                "name": p.name,
                "key": p.path,
                "value": "" if mixed else values[0],
                "mixed": mixed,
                "overridden": any(self._seq.is_cell_overridden(t, c, p.path) for t, c in sel),
                "hint": f"default {p.default} · {p.type_label}",
            })
        row_label = (f"{tests[0]} at every condition" if len(tests) == 1
                     else f"these {len(tests)} tests at every condition")
        return {"empty": False, "title": title, "subtitle": subtitle, "idle": idle_text,
                "sections": [{"name": k, "props": v} for k, v in sections.items()], "rowLabel": row_label}

    def _scope_cells(self, scope: str) -> list[tuple[str, str]]:
        sel = self._selection()
        if scope == "row":
            tests = list(dict.fromkeys(t for t, _ in sel))
            return [(t, c) for t in tests for c in self._seq.condition_names]
        return sel

    @pyqtSlot(str, str, str, result=bool)
    def setCellProperty(self, name, text, scope):
        """Set a property on the selected cells (scope "cells") or on every condition of
        the selected tests (scope "row"). Unchanged values are ignored."""
        cells = self._scope_cells(scope)
        current = {self._seq.cell_value(t, c, name) for t, c in cells} if cells else set()
        if current == {text.strip()}:
            return True
        ok = self._try(self._seq.set_cell_setting, cells, name, text)
        if not ok:
            self.changed.emit()   # put the field back to the stored value
        elif len(cells) > 1:
            self.message.emit(f"Set {name} on {len(cells)} cells")
        return ok

    @pyqtSlot(str, str)
    def resetCellProperty(self, name, scope):
        cells = self._scope_cells(scope)
        if self._try(self._seq.reset_cell_setting, cells, name):
            self.message.emit(f"{name.split('.')[-1]} back to the test default" + (f" on {len(cells)} cells" if len(cells) > 1 else ""))

    @pyqtSlot(str, str)
    def toggleCell(self, test, cond):
        self._try(self._seq.toggle_cell, test, cond)

    @pyqtSlot(str, str)
    def toggleSplit(self, test, letter):
        self._try(self._seq.toggle_split, test, letter)

    # ------------------------------------------------------------ run plan / validation
    @pyqtProperty(int, notify=changed)
    def runCount(self):
        return self._seq.run_count()

    @pyqtProperty(int, notify=changed)
    def tempChanges(self):
        return self._seq.temp_changes()

    @pyqtProperty(str, notify=changed)
    def duration(self):
        m = self._seq.duration_minutes()
        return f"{m // 60} h {m % 60:02d} m"

    @pyqtProperty("QVariantList", notify=changed)
    def runPlan(self):
        """One entry per chamber temperature, in run order: its conditions, each with the tests (by their XML
        instance names, in the coverage table's order) that run there."""
        tags = {t.name: t.tag for t in self._seq.tests}
        return [{"temp": f"{fmt_num(t)} °C", "step": f"step {i}",
                 "runs": sum(len(tests) for _, tests in groups),
                 "conditions": [{"label": self._cond_display(c),
                                 "tests": [{"name": n, "tag": tags[n]} for n in tests]} for c, tests in groups]}
                for i, (t, groups) in enumerate(self._seq.run_plan(), 1)]

    @pyqtProperty("QVariantList", notify=changed)
    def validation(self):
        return [{"level": m.level, "text": m.text} for m in self._messages()]

    # ------------------------------------------------------------ files
    @pyqtSlot(result=str)
    def generateXml(self):
        try:
            return document.to_xml(self._seq)
        except ValueError as e:   # an exception escaping a slot would abort the app
            self.message.emit(f"Can't generate the XML: {e}")
            return f"Can't generate the XML: {e}"

    @pyqtSlot()
    def save(self):
        if self._path is None:
            self.saveAs()
            return
        self._write(self._path)

    @pyqtSlot()
    def saveAs(self):
        path, _ = QFileDialog.getSaveFileName(None, "Save sequence", f"{self._seq.name}.xml",
                                              "Sequence (*.xml)")
        if path:
            self._seq.name = Path(path).stem
            self._write(Path(path))

    def _write(self, path: Path) -> None:
        if self._has_errors():
            self.message.emit("Fix validation errors before saving")
            return
        try:
            self._path = document.write(self._seq, path)
        except (ValueError, OSError) as e:   # nothing written for a ValueError: the XML is built first
            self.message.emit(f"Couldn't save: {e}")
            return
        self._dirty = False
        self.message.emit(f"Saved {self._path.name} and {document.sidecar_path(self._path).name}")
        self.changed.emit()

    @pyqtSlot()
    def open(self):
        path, _ = QFileDialog.getOpenFileName(None, "Open sequence", "",
                                              "Sequence (*.xml);;Old editor's sequence (*.yaml *.yml)")
        if path:
            self.openFile(path)

    def openFile(self, path: str | Path) -> bool:
        path = Path(path)
        try:
            opened = document.read(path)
        except (ValueError, OSError) as e:   # the library's SequenceFileError is a ValueError
            self.message.emit(f"Couldn't open {path.name}: {e}")
            return False
        self._set_sequence(opened.sequence, opened.path)
        self._dirty = path.suffix.lower() != ".xml"     # an import isn't saved until Save
        self.message.emit(" · ".join([f"Opened {path.name}", *opened.notes]))
        return True

    @pyqtSlot()
    def newSequence(self):
        self._set_sequence(Sequence("Untitled", dict(self._seq.defaults), rails=list(self._seq.rails),
                                    release_dir=self._seq.release_dir), None)
        self.message.emit("New sequence — add conditions, tests and rules")

    @pyqtSlot()
    def exportXlsx(self):
        from . import excel   # imported on first use: openpyxl is slow to load
        path, _ = QFileDialog.getSaveFileName(None, "Export to Excel", f"{self._seq.name}.xlsx",
                                              "Excel (*.xlsx)")
        if path:
            out = excel.export_xlsx(self._seq, path)
            self.message.emit(f"Exported {out.name}")

    @pyqtSlot()
    def importXlsx(self):
        from . import excel   # imported on first use: openpyxl is slow to load
        path, _ = QFileDialog.getOpenFileName(None, "Import from Excel", "", "Excel (*.xlsx)")
        if not path:
            return
        try:
            seq = excel.import_xlsx(path, self._seq)
        except Exception as e:  # noqa: BLE001
            self.message.emit(f"Import failed: {e}")
            return
        self._set_sequence(seq, None)
        self._dirty = True
        self.message.emit(f"Imported {len(seq.tests)} tests and {len(seq.conditions)} conditions")
        self.changed.emit()
