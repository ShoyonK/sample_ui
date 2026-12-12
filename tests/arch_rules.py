"""Architecture checks shared by SiBench's and the Debug Harness's architecture tests: one implementation of each
rule, applied to each app's files. Each returns the offenders (empty when the rule holds)."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path
from typing import Iterable, Iterator, List, Sequence

INTERACTIVE = ("AppButton", "IconButton", "AppTextField", "SegmentedControl", "AppCheckBox", "AppComboBox")
CLICKABLE = ("AppButton", "IconButton")


def imports(path: Path) -> Iterator[str]:
    """Every module a file imports. "from a.b import c" yields a.b and a.b.c, since c may be a module."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module
            for alias in node.names:
                yield f"{node.module}.{alias.name}"


def top_level(path: Path) -> set:
    """The top-level packages a file imports (relative imports aren't used)."""
    return {m.split(".")[0] for m in imports(path)}


def is_stdlib(name: str) -> bool:
    return name in sys.stdlib_module_names


def lambda_properties(files: Iterable[Path], root: Path) -> List[str]:
    """qprop(...) for a stored value, @pyqtProperty for a computed one; no lambda properties."""
    return [f"{p.relative_to(root).as_posix()}:{n}" for p in files
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
            if re.search(r"pyqtProperty\(.*\blambda\s+self", line)]


def huge_files(files: Iterable[Path], root: Path, limit: int = 900) -> dict:
    sizes = {p.relative_to(root).as_posix(): len(p.read_text(encoding="utf-8").splitlines()) for p in files}
    return {k: v for k, v in sizes.items() if v > limit}


def form_logic(ui_files: Sequence[Path]) -> List[str]:
    """Design Studio forms hold layout only: no functions, handlers, Connections or ViewModel references."""
    problems = []
    for path in ui_files:
        text = re.sub(r"//.*", "", path.read_text(encoding="utf-8"))
        for pattern, why in ((r"\bfunction\b", "function"), (r"\bon[A-Z]\w*\s*:", "signal handler"),
                             (r"\bConnections\b", "Connections"), (r"\bapp\.", "ViewModel reference"),
                             (r"\bvm\.", "ViewModel reference"), (r"=>", "arrow function")):
            if re.search(pattern, text):
                problems.append(f"{path.name}: {why}")
    return problems


def _blocks(text: str, types: Sequence[str]) -> Iterator[tuple]:
    """(type, body, line) of every `Type {...}` block of these types."""
    for match in re.finditer(r"\b(%s)\s*\{" % "|".join(types), text):
        depth, i = 1, match.end()
        while depth and i < len(text):
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        yield match.group(1), text[match.end():i], text[: match.start()].count("\n") + 1


def unnamed_interactive(ui_files: Sequence[Path]) -> List[str]:
    """Tests find controls by objectName, so every interactive control in a form has one."""
    return [f"{p.name}:{line} {kind}" for p in ui_files
            for kind, body, line in _blocks(p.read_text(encoding="utf-8"), INTERACTIVE) if "objectName" not in body]


def unwired_buttons(ui_files: Sequence[Path]) -> List[str]:
    """Every button a form exposes is clicked somewhere in its wrapper: a button nothing handles does nothing."""
    problems = []
    for path in ui_files:
        wrapper = path.with_name(path.name.replace("Form.ui.qml", ".qml"))
        wired = wrapper.read_text(encoding="utf-8") if wrapper.exists() else ""
        for kind, body, line in _blocks(path.read_text(encoding="utf-8"), CLICKABLE):
            found = re.search(r"\bid:\s*(\w+)", body)
            if found and not re.search(r"\b%s\.onClicked\s*:" % found.group(1), wired):
                problems.append(f"{path.name}:{line} {found.group(1)}")
    return problems


def forms_without_wrapper(ui_files: Sequence[Path]) -> List[str]:
    return [p.name for p in ui_files if not p.with_name(p.name.replace("Form.ui.qml", ".qml")).exists()]


def literal_font_sizes(qml_files: Iterable[Path]) -> List[str]:
    """All text sizes go through Theme tokens so Theme.fontScale controls them in one place."""
    return [f"{p.name}:{n}" for p in qml_files
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
            if re.search(r"pixelSize:\s*\d", line)]


# API doc: no GUI imports the bench's hardware or test libraries (BenchUtils, SwitchUtils, dut_control, NI drivers,
# pandas); the station does that work.
FORBIDDEN_EVERYWHERE = ("pandas", "nidaqmx", "pyvisa", "BenchUtils", "SwitchUtils", "dut_control")
