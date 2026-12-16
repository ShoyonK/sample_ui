"""Excel import/export in the "horizontal" layout: conditions across columns, tests down rows.

    A              B      C       D      ...   (one column per condition)
 1  Condition      rt     cold    hot
 2  Temperature    25     -40     85
 3  Soak (min)     5      5       5
 4  VDD_DIG        1.8    1.8     1.8
 ...
10  (blank)
11  Test           rt     cold    hot          Splits   Tag
12  rx_sens        X      X       X            ABCDEF   rx

Every row between Condition and the blank row is an environment row: Temperature, Soak,
then one row per rail. Rails are whatever rows the sheet has, so add a row to add a rail.
Soak is in minutes ("Soak (min)"); a sheet from the old editor, whose row is "Soak", is in seconds.

On import, each test row becomes a per-test rule. Tag rules can be rebuilt in the editor.
"""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from .model import FIXED_KEYS, SOAK, SPLITS, Condition, Rule, Sequence, Test

SOAK_ROW = "Soak (min)"
OLD_SOAK_ROWS = ("soak", "soak time")   # the old editor's sheets: seconds

HEAD_FILL = PatternFill("solid", fgColor="F1EFE8")
BOLD = Font(bold=True)
SHEET = "Horizontal"


def export_xlsx(seq: Sequence, path: str | Path) -> Path:
    path = Path(path).with_suffix(".xlsx")
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET
    conds = seq.conditions
    n = len(conds)

    env_rows = [("Condition", [c.name for c in conds]),
                ("Temperature", [c.temp for c in conds]),
                (SOAK_ROW, [seq.value(c, SOAK) for c in conds])]
    env_rows += [(r, [seq.value(c, r) for c in conds]) for r in seq.rails]
    for i, (lab, vals) in enumerate(env_rows, 1):
        ws.cell(i, 1, lab).font = BOLD
        ws.cell(i, 1).fill = HEAD_FILL
        for j, v in enumerate(vals, 2):
            cell = ws.cell(i, j, v)
            cell.alignment = Alignment(horizontal="center")
            if i == 1:
                cell.font = BOLD
                cell.fill = HEAD_FILL

    test_hdr = len(env_rows) + 2
    for j, v in enumerate(["Test", *[c.name for c in conds], "Splits", "Tag"], 1):
        cell = ws.cell(test_hdr, j, v)
        cell.font = BOLD
        cell.fill = HEAD_FILL
        cell.alignment = Alignment(horizontal="center" if j > 1 else "left")

    for i, t in enumerate(seq.tests, test_hdr + 1):
        ws.cell(i, 1, t.name)
        for j, c in enumerate(conds, 2):
            if seq.runs_at(t, c.name):
                ws.cell(i, j, "X").alignment = Alignment(horizontal="center")
        ws.cell(i, n + 2, "".join(sorted(seq.splits_for(t))))
        ws.cell(i, n + 3, t.tag)

    last = test_hdr + max(len(seq.tests), 1) + 50
    if n:
        dv = DataValidation(type="list", formula1='"X"', allow_blank=True,
                            error="Use X to mark a test, or leave blank", showErrorMessage=True)
        ws.add_data_validation(dv)
        dv.add(f"B{test_hdr + 1}:{ws.cell(1, n + 1).column_letter}{last}")

    ws.column_dimensions["A"].width = 20
    ws.freeze_panes = ws.cell(2, 2)
    wb.save(path)
    return path


def _num(v, where: str) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{where}: expected a number, got {v!r}") from None


def import_xlsx(path: str | Path, base: Sequence) -> Sequence:
    """Build a new sequence from the sheet. Defaults come from `base`."""
    wb = load_workbook(path, data_only=True)
    ws = wb[SHEET] if SHEET in wb.sheetnames else wb.active
    rows = [[c.value for c in r] for r in ws.iter_rows()]
    first_col = [str(r[0]).strip() if r and r[0] is not None else "" for r in rows]

    def row_of(name: str) -> int:
        for i, v in enumerate(first_col):
            if v.lower() == name.lower():
                return i
        raise ValueError(f"Row '{name}' not found in column A")

    cond_row = rows[row_of("Condition")]
    names = []
    for v in cond_row[1:]:
        if v is None or str(v).strip() == "":
            break
        names.append(str(v).strip())
    if not names:
        raise ValueError("No condition columns found in row 'Condition'")

    # Environment rows: everything under "Condition" until the first blank row.
    env_rows: dict[str, list] = {}
    i = row_of("Condition") + 1
    while i < len(rows) and first_col[i]:
        env_rows[first_col[i]] = rows[i]
        i += 1
    by_lower = {k.lower(): k for k in env_rows}
    if "temperature" not in by_lower:
        raise ValueError("Row 'Temperature' not found under 'Condition'")
    temps = env_rows[by_lower["temperature"]]
    soak_key = by_lower.get(SOAK_ROW.lower())
    old_soak_key = next((by_lower[k] for k in OLD_SOAK_ROWS if k in by_lower), None)
    rails = [k for k in env_rows if k.lower() not in ("temperature", SOAK_ROW.lower(), *OLD_SOAK_ROWS, "dut pos")]

    # Defaults: soak/DUT position from the current sequence. A rail keeps its current
    # default if it exists there; a new rail defaults to its value in the first column.
    defaults = {k: base.defaults[k] for k in FIXED_KEYS}
    for r in rails:
        first = env_rows[r][1] if len(env_rows[r]) > 1 else None
        defaults[r] = base.defaults[r] if r in base.defaults else _num(first, f"{r} for {names[0]}")
    env = {r: env_rows[r] for r in rails}
    if soak_key:
        env[SOAK] = env_rows[soak_key]
    elif old_soak_key:   # seconds in the old editor's sheets
        env[SOAK] = [v if j == 0 or v is None else _num(v, f"Soak for column {j}") / 60.0
                     for j, v in enumerate(env_rows[old_soak_key])]

    conditions = []
    for j, name in enumerate(names, 1):
        temp = _num(temps[j], f"Temperature for {name}")
        ov = {}
        for k, row in env.items():
            if j < len(row) and row[j] is not None:
                v = _num(row[j], f"{k} for {name}")
                if v != defaults[k]:
                    ov[k] = v
        conditions.append(Condition(name, temp, ov))

    hdr_i = row_of("Test")
    hdr = [str(v).strip() if v is not None else "" for v in rows[hdr_i]]
    col = {v: i for i, v in enumerate(hdr) if v}
    missing = [n for n in names if n not in col]
    if missing:
        raise ValueError(f"Test header is missing condition columns: {', '.join(missing)}")

    tests, rules = [], []
    for r in rows[hdr_i + 1:]:
        if not r or r[0] is None or str(r[0]).strip() == "":
            break
        name = str(r[0]).strip()
        tag = str(r[col["Tag"]]).strip() if "Tag" in col and r[col["Tag"]] else "imported"
        at = [n for n in names if str(r[col[n]] or "").strip().upper() == "X"]
        raw = str(r[col["Splits"]] or "A") if "Splits" in col else "A"
        splits = [s for s in SPLITS if s in raw.upper()]
        if not splits:
            raise ValueError(f"{name}: splits '{raw}' must use letters {''.join(SPLITS)}")
        # a test the current sequence has keeps its description and inputs; others get theirs from the workspace
        known = base.test(name) if name in base.test_names else None
        tests.append(Test(name, tag, known.description if known else "", list(known.props) if known else []))
        if at:
            rules.append(Rule("test", name, at, splits))
    if not tests:
        raise ValueError("No test rows found under 'Test'")

    seq_name = Path(path).stem
    # the sheet has no release folder: keep the one already set
    seq = Sequence(seq_name, defaults, conditions, tests, rules, rails=rails, release_dir=base.release_dir)
    seq.sort_conditions()
    return seq
