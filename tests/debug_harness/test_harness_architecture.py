"""The Debug Harness keeps SiBench's layers (docs/ARCHITECTURE.md) and shares, never copies, the kit.

Same rules as tests/unit/test_architecture.py, through the same checks (arch_rules.py), on the harness and the kit.
"""

from __future__ import annotations

import re
from pathlib import Path

import arch_rules

SRC = Path(__file__).resolve().parents[2] / "src"
HARNESS = SRC / "debug_harness"
KIT = SRC / "bench_kit"
UI_FILES = sorted((HARNESS / "qml").rglob("*.ui.qml"))


def _py(root: Path, sub: str = ""):
    return sorted((root / sub).rglob("*.py"))


def _offenders(files, bad):
    return [(p.relative_to(SRC).as_posix(), m) for p in files for m in arch_rules.imports(p) if bad(m)]


def test_the_harness_never_imports_sibench():
    """Two tools on one kit: what both need moves to bench_kit, never across."""
    assert _offenders(_py(HARNESS), lambda m: m.startswith("sibench_ui")) == []


def test_neither_the_harness_nor_the_kit_imports_hardware_or_test_libraries():
    files = _py(HARNESS) + _py(KIT)
    assert _offenders(files, lambda m: m.split(".")[0] in arch_rules.FORBIDDEN_EVERYWHERE) == []


def test_the_kit_qml_uses_no_application_module():
    """SiBench's own widgets and tokens (SiBench.Widgets) stay in SiBench: the kit can't depend on them."""
    offenders = [p.name for p in (KIT / "qml").rglob("*.qml")
                 if re.search(r"^import (SiBench|DebugHarness)", p.read_text(encoding="utf-8"), re.M)]
    assert offenders == []


def test_the_kit_imports_no_application():
    allowed = {"bench_kit", "PyQt5", "station_protocol", "station_client", "typing_extensions", "__future__"}
    assert [(p.name, m) for p in _py(KIT) for m in arch_rules.top_level(p)
            if m not in allowed and not arch_rules.is_stdlib(m)] == []


def test_only_the_kits_qt_folder_uses_qt():
    plain = [p for p in _py(KIT) if "qt" not in p.relative_to(KIT).parts]
    assert _offenders(plain, lambda m: m.startswith("PyQt5")) == []


def test_models_import_only_the_standard_library_and_each_other():
    allowed = ("debug_harness.models", "station_protocol.errors", "harness_api.workspace")
    assert _offenders(_py(HARNESS, "models"), lambda m: m.split(".")[0] in ("debug_harness", "bench_kit", "PyQt5", "harness_api",
                                                                          "station_protocol", "station_client")
                      and not m.startswith(allowed)) == []


def test_core_is_pure():
    assert _offenders(_py(HARNESS, "core"), lambda m: m.startswith("PyQt5")) == []
    calls = re.compile(r"\.(read_text|write_text|read_bytes|write_bytes|mkdir|unlink|stat|glob|rglob)\(|open\(")
    assert [f"{p.name}:{n}" for p in _py(HARNESS, "core")
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if calls.search(line)] == []


def test_only_viewmodels_and_the_app_use_qt():
    files = _py(HARNESS, "state") + _py(HARNESS, "stores") + _py(HARNESS, "gateway") + _py(HARNESS, "models") + [
        p for p in _py(HARNESS, "domains") if "viewmodel" not in p.name]
    assert _offenders(files, lambda m: m.startswith("PyQt5")) == []


def test_viewmodels_reach_the_station_only_through_services():
    vms = sorted(HARNESS.rglob("*viewmodel*.py"))
    assert vms and _offenders(vms, lambda m: m.startswith(("debug_harness.gateway", "station_client"))) == []


def test_only_the_composition_root_and_backends_see_the_whole_station():
    assert [p.relative_to(HARNESS).as_posix() for p in _py(HARNESS)
            if "HarnessGateway" in p.read_text(encoding="utf-8")
            and p.relative_to(HARNESS).parts[0] not in ("app", "gateway")] == []


def test_services_use_the_fake_only_through_the_port():
    files = [p for p in _py(HARNESS) if p.relative_to(HARNESS).parts[0] not in ("app", "gateway")]
    assert _offenders(files, lambda m: m.startswith("debug_harness.gateway.fake")) == []


def test_one_way_to_declare_a_qt_property():
    assert arch_rules.lambda_properties(_py(HARNESS), HARNESS) == []


def test_no_python_file_is_huge():
    assert arch_rules.huge_files(_py(HARNESS) + _py(KIT), SRC, limit=600) == {}


# ---- QML: the same Design Studio rules as SiBench --------------------------------------------------------------

def test_there_are_forms_to_check():
    assert len(UI_FILES) >= 5


def test_forms_have_no_logic():
    assert arch_rules.form_logic(UI_FILES) == []


def test_interactive_elements_in_forms_have_object_names():
    assert arch_rules.unnamed_interactive(UI_FILES) == []


def test_every_form_has_a_wrapper():
    assert arch_rules.forms_without_wrapper(UI_FILES) == []


def test_every_button_in_a_form_is_wired_in_its_wrapper():
    assert arch_rules.unwired_buttons(UI_FILES) == []


def test_font_sizes_come_from_the_theme():
    kit_qml = [p for p in (KIT / "qml").rglob("*.qml") if p.parent.name != "Theme"]
    assert arch_rules.literal_font_sizes(list((HARNESS / "qml").rglob("*.qml")) + kit_qml) == []


def test_qml_uses_the_kit_by_module_never_by_path():
    """Theme and components come from `import BenchKit.Theme 1.0` / `BenchKit.Components 1.0`, one copy for both
    apps; a relative import of a theme or components folder would mean a copy crept back."""
    offenders = [p.name for root in (HARNESS, SRC / "sibench_ui") for p in (root / "qml").rglob("*.qml")
                 if re.search(r'^import\s+"(\.\./)*(theme|components)', p.read_text(encoding="utf-8"), re.M)]
    assert offenders == []
