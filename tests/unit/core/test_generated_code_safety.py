"""Generated scripts (core/ops.py, core/codegen.py) run every op, stay valid Python whatever the files' names
hold, and call the method they name. Found in the third review."""

import ast
import datetime as dt

from sibench_ui.core import codegen
from sibench_ui.core.ops import code_lines
from sibench_ui.models.actions import Action

NOW = dt.datetime(2026, 1, 1)


def script(*ops, functions=None, name="a"):
    return codegen.generate([Action(name, list(ops))], functions or {}, now=NOW)


def test_a_custom_function_that_returns_doesnt_end_the_script():
    """Its top-level return (allowed on the station) was pasted into main(dut), so later ops never ran."""
    code = script({"type": "custom_function", "function_name": "rssi"},
                  {"type": "register_write", "register": "BUFC.LPMODE", "value": 1},
                  functions={"rssi": "r = dut.rta.lpw.GetRSSI()\nreturn r\n"})
    main = next(n for n in ast.parse(code).body if isinstance(n, ast.FunctionDef) and n.name == "main")
    assert not any(isinstance(n, ast.Return) for n in main.body)
    assert "_custom_rssi(dut)" in code and "dut.rm.writeByName('BUFC.LPMODE'" in code


def test_a_custom_function_without_a_return_is_pasted_as_it_is():
    """So what it assigns stays visible to the ops after it, as on the station."""
    lines = code_lines({"type": "custom_function", "function_name": "init"}, {"init": "def f():\n    return 1\nx = f()"})
    assert lines == ["# Custom function: init", "def f():", "    return 1", "x = f()"]


def test_quotes_and_newlines_in_names_cant_break_or_inject_into_the_script():
    evil = "X'); import os; os.system('boom'); ('"
    code = script({"type": "field_write", "register": "BUFC.LPMODE", "field": evil, "value": 1},
                  {"type": "rf_switch", "path": evil},
                  {"type": "load_phy", "phy_name": "p\nimport os", "method_name": "load.os.system('x')"},
                  name="name\nimport os")
    tree = ast.parse(code)   # still valid Python
    imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert [type(n).__name__ for n in imports] == ["ImportFrom", "ImportFrom"]   # only the template's own
    assert "os.system" not in "".join(ast.unparse(n) for n in ast.walk(tree) if isinstance(n, ast.Call)
                                      and "system" in ast.unparse(n.func))


def test_a_top_level_dut_control_method_is_called_once_not_twice():
    lines = code_lines({"type": "dut_control_method", "method_path": "Reset", "params": {}}, {})
    assert lines == ["dut.dut_control.Reset(**{})"]
    lines = code_lines({"type": "dut_control_method", "method_path": "lpw.ble.Start", "method_name": "Start",
                        "params": {"ch": 37}}, {})
    assert lines == ["dut.dut_control.lpw.ble.Start(**{'ch': 37})"]
