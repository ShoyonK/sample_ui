"""Architecture rules, checked statically so they can't erode."""

import ast
import re
from pathlib import Path

import arch_rules

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "sibench_ui"
FORBIDDEN_EVERYWHERE = arch_rules.FORBIDDEN_EVERYWHERE


_imports = arch_rules.imports


def _viewmodel_files():
    """ViewModels live in *viewmodel.py / *viewmodels.py files; test_only_viewmodels_use_qt keeps it that way."""
    return sorted(PACKAGE.rglob("*viewmodel*.py"))


def _py_files(sub: str):
    return sorted((PACKAGE / sub).rglob("*.py"))


SRC = PACKAGE.parent


_top_level = arch_rules.top_level


def test_the_protocol_imports_nothing_of_any_application():
    """station_protocol is shared by every tool and the station service, and will move to the station's
    repository: it may use the standard library, pydantic and typing_extensions only."""
    allowed = {"station_protocol", "pydantic", "pydantic_core", "typing_extensions", "__future__"}
    offenders = [(p.name, m) for p in sorted((SRC / "station_protocol").rglob("*.py")) for m in _top_level(p)
                 if m not in allowed and not _is_stdlib(m)]
    assert offenders == []


def test_the_test_sequence_library_imports_nothing_of_any_tool():
    """test_sequence is shared by the station service, the harness, the Sequence Editor and SiBench (L-8): it may
    use the standard library and lxml only."""
    allowed = {"test_sequence", "lxml", "__future__"}
    offenders = [(p.name, m) for p in sorted((SRC / "test_sequence").rglob("*.py")) for m in _top_level(p)
                 if m not in allowed and not _is_stdlib(m)]
    assert offenders == []


def test_the_station_client_uses_only_the_protocol():
    """station_client is any tool's client (the debug harness's too): no GUI, no Qt."""
    allowed = {"station_client", "station_protocol", "typing_extensions", "orjson", "__future__"}   # orjson: trace.py
    offenders = [(p.name, m) for p in sorted((SRC / "station_client").rglob("*.py")) for m in _top_level(p)
                 if m not in allowed and not _is_stdlib(m)]
    assert offenders == []


def test_the_conformance_suite_uses_only_the_shared_packages():
    """tests/contract moves to the station's repository as-is, except its marked local-station part."""
    contract = SRC.parent / "tests" / "contract"
    allowed = {"station_client", "station_protocol", "pytest", "__future__"}
    offenders = []
    for path in sorted(contract.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        local = {id(n) for c in ast.walk(tree) if isinstance(c, ast.ClassDef) and c.name == "LocalStation"
                 for n in ast.walk(c)}
        for node in ast.walk(tree):
            if id(node) in local:
                continue   # this repository's fake: the one part the station's repository replaces
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
            offenders += [(path.name, n) for n in names
                          if n.split(".")[0] not in allowed and not _is_stdlib(n.split(".")[0])]
    assert offenders == []


_is_stdlib = arch_rules.is_stdlib


def test_core_has_no_qt():
    offenders = [(p.name, m) for p in _py_files("core") for m in _imports(p) if m.startswith("PyQt5")]
    assert offenders == []


def test_core_never_touches_the_disk():
    """core/ is pure functions: files are read and written in stores/ (or by the services)."""
    calls = re.compile(r"\.(read_text|write_text|read_bytes|write_bytes|mkdir|unlink|stat|glob|rglob)\(|open\(")
    offenders = [f"{p.name}:{n}" for p in _py_files("core")
                 for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if calls.search(line)]
    assert offenders == []


MODEL_DEPENDENCIES = ("sibench_ui.models", "sibench_ui.core.bits", "sibench_ui.core.formatting", "sibench_ui.gateway.errors",
                      "bench_kit.zoom")


def test_models_import_only_the_standard_library_and_each_other():
    """Any layer can use models/ without import cycles, so models/ must not reach back up into them."""
    def imported(path: Path):   # "from sibench_ui.core import bits" counts as sibench_ui.core.bits
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                yield from (a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                yield from (f"{node.module}.{a.name}" for a in node.names)

    offenders = [(p.name, m) for p in _py_files("models") for m in imported(p)
                 if m.startswith(("sibench_ui", "bench_kit", "PyQt5", "pydantic")) and not m.startswith(MODEL_DEPENDENCIES)]
    assert offenders == []


def test_only_the_composition_root_and_backends_see_the_whole_station():
    """Services depend on the area interface they use (gateway/port.py), so a change stays in its area."""
    offenders = [p.relative_to(PACKAGE).as_posix() for p in PACKAGE.rglob("*.py")
                 if "StationGateway" in p.read_text(encoding="utf-8")
                 and p.relative_to(PACKAGE).parts[0] not in ("app", "gateway")]
    assert offenders == []


def test_one_way_to_declare_a_qt_property():
    """qprop(...) for a stored value (bench_kit.qt.viewmodel), @pyqtProperty for a computed one."""
    assert arch_rules.lambda_properties(PACKAGE.rglob("*.py"), PACKAGE) == []


def test_viewmodels_reach_the_station_only_through_services():
    """Errors have one owner: services make station calls and report unexpected failures (ErrorPresenter);
    ViewModels show results inline or toast input and file problems, and never call the gateway."""
    offenders = [(p.name, m) for p in _viewmodel_files() for m in _imports(p)
                 if m.startswith(("sibench_ui.gateway.port", "sibench_ui.shared.error_presenter"))]
    assert offenders == []


def test_only_viewmodels_use_qt():
    """Services, state, stores and the gateway are plain Python. In domains/, Qt means a ViewModel, and a
    ViewModel's file is named for it, so the ViewModel rules above see every one."""
    files = _py_files("state") + _py_files("stores") + _py_files("gateway") + [
        p for p in _py_files("domains") if "viewmodel" not in p.name]
    offenders = [(p.relative_to(PACKAGE).as_posix(), m) for p in files for m in _imports(p) if m.startswith("PyQt5")]
    assert offenders == []


def test_frontend_never_imports_hardware_or_test_libraries():
    """API doc: the GUI never imports BenchUtils, SwitchUtils, dut_control, NI drivers or pandas."""
    offenders = [(p.name, m) for p in PACKAGE.rglob("*.py") for m in _imports(p)
                 if m.split(".")[0] in FORBIDDEN_EVERYWHERE]
    assert offenders == []


def test_sibench_never_imports_the_harness():
    """Two tools on one kit: what both need moves to bench_kit, never across."""
    offenders = [(p.name, m) for p in PACKAGE.rglob("*.py") for m in _imports(p) if m.startswith("debug_harness")]
    assert offenders == []


def test_viewmodels_never_touch_the_gateway_directly():
    offenders = [(p.name, m) for p in _viewmodel_files() for m in _imports(p)
                 if m.startswith("sibench_ui.gateway.fake")]
    assert offenders == []


def test_no_python_file_is_huge():
    assert arch_rules.huge_files(PACKAGE.rglob("*.py"), PACKAGE) == {}   # aim for about 600; 900 is the hard limit


# ---- Design Studio rules for .ui.qml forms (docs/FRONTEND_PLAN.md section 5) ---------------

UI_FILES = sorted((PACKAGE / "qml").rglob("*.ui.qml"))


def test_there_are_forms_to_check():
    assert len(UI_FILES) >= 15


def test_forms_have_no_logic():
    assert arch_rules.form_logic(UI_FILES) == []


def test_interactive_elements_in_forms_have_object_names():
    assert arch_rules.unnamed_interactive(UI_FILES) == []


def test_every_form_has_a_wrapper():
    assert arch_rules.forms_without_wrapper(UI_FILES) == []


def test_font_sizes_come_from_the_theme():
    """All text sizes go through Theme tokens (the shared kit's Theme.qml) so Theme.fontScale controls them."""
    assert arch_rules.literal_font_sizes((PACKAGE / "qml").rglob("*.qml")) == []


def test_every_button_in_a_form_is_wired_in_its_wrapper():
    assert arch_rules.unwired_buttons(UI_FILES) == []
