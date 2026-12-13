"""Reading and writing sequence files (`ArrayOfTestSequence`), checked against TestSequenceLibrary.xsd.

Reading refuses a file the schema rejects, with every problem. Writing produces a file the schema accepts, or
refuses; it writes UTF-8 through a temporary file that then replaces the old one, so a file is never half-written.
Reading a file and writing it back gives an equivalent file: every element the schema allows is kept.
"""

from __future__ import annotations

import os
import re
import tempfile
import threading
from functools import cache
from pathlib import Path

from lxml import etree

from test_sequence.issues import Issue, SequenceFileError
from test_sequence.model import (
    DEPRECATED_LISTS, ActionBlockInstance, ArrayOfTestSequence, Conditions, EnvPreset, Limit, OverrideProp,
    TestGroup, TestInstance, TestSequence,
)
from test_sequence.xmlparse import as_bytes, parser, syntax_message, text_of

SCHEMA_DIR = Path(__file__).with_name("schema")
SEQUENCE_XSD = SCHEMA_DIR / "TestSequenceLibrary.xsd"
SCHEMA_VERSION = "1.2"


_SCHEMA_LOCK = threading.Lock()   # validating writes the schema's own error log: one call at a time


@cache
def _schema() -> etree.XMLSchema:
    return etree.XMLSchema(etree.parse(str(SEQUENCE_XSD), parser()))


# ---------------------------------------------------------------- reading


def schema_issues(data: str | bytes) -> tuple[tuple[Issue, ...], etree._Element | None]:
    """Whether the text is well-formed and the schema accepts it: its problems, and its root if it parsed."""
    try:
        root = etree.fromstring(as_bytes(data), parser())
    except etree.XMLSyntaxError as e:
        return (Issue("error", "", syntax_message(e), e.lineno),), None
    schema = _schema()
    with _SCHEMA_LOCK:
        if schema.validate(root):
            return (), root
        errors = list(schema.error_log)
    return tuple(Issue("error", _path(e.path), e.message, e.line) for e in errors), root


def parse_sequence(data: str | bytes) -> ArrayOfTestSequence:
    issues, root = schema_issues(data)
    if issues or root is None:
        raise SequenceFileError(issues)
    return _array(root)


def read_sequence(path: str | os.PathLike[str]) -> ArrayOfTestSequence:
    return parse_sequence(Path(path).read_bytes())


def _array(root: etree._Element) -> ArrayOfTestSequence:
    return ArrayOfTestSequence(
        sequences=tuple(_sequence(e) for e in root.findall("TestSequence")),
        folder_id=root.get("FolderID"), version=root.get("version"))


def _sequence(e: etree._Element) -> TestSequence:
    conditions = _child(e, "Conditions")
    preset = _child(conditions, "env-preset")
    limit = e.find("Limit")
    return TestSequence(
        name=_req(e, "TestSequenceName"), dut_position=int(_req(e, "DUT_Position").strip()),
        dut_enabled=_bool(_req(e, "DUT_enabled")),
        groups=tuple(_group(g) for g in e.findall("TestGroup")),
        conditions=Conditions(
            env_preset=EnvPreset(preset.get("name", ""), text_of(preset), preset.get("soak-time-min")),
            release_dir=_req(conditions, "release_dir"), action_block_dir=_opt(conditions, "action_block_dir")),
        limit=Limit(_req(limit, "limit_file")) if limit is not None else None,
        dut_type=_opt(e, "DUT_type"), comments=_opt(e, "Comments"))


def _group(e: etree._Element) -> TestGroup:
    selected = _opt(e, "TestGroupSelected")
    return TestGroup(name=_req(e, "TestGroupName"),
                     instances=tuple(_instance(i) for i in _child(e, "TestInstanceList").findall("TestInstance")),
                     selected=_bool(selected) if selected is not None else None)


def _instance(e: etree._Element) -> TestInstance:
    blocks = e.find("ActionBlockInstanceList")
    overrides = e.find("TestInstanceOverrides")
    use_exclude = _opt(e, "UseExcludeList")
    return TestInstance(
        group_name=_req(e, "TestInstanceGroupName"), name=_req(e, "TestInstanceName"),
        test_type=_req(e, "TestType"), selected=_bool(_req(e, "TestSelected")),
        description=_req(e, "Description"), type_guid=_opt(e, "TestTypeGUID"),
        time_secs=_double(_opt(e, "TestTime_secs")), time_mins=_double(_opt(e, "TestTime_mins")),
        time_hours=_double(_opt(e, "TestTime_hours")),
        use_exclude_list=_bool(use_exclude, default=True) if use_exclude is not None else None,
        deprecated_lists=tuple((n, t) for n in DEPRECATED_LISTS if (t := _opt(e, n)) is not None),
        action_blocks=tuple(_block(b) for b in blocks.findall("ActionBlockInstance")) if blocks is not None else None,
        phy_name=_opt(e, "PHYName"), exclude=_opt(e, "Exclude"), include=_opt(e, "Include"),
        overrides=tuple(OverrideProp(p.get("name"), p.get("value")) for p in overrides.findall("prop"))
        if overrides is not None else None)


def _block(e: etree._Element) -> ActionBlockInstance:
    retry = _opt(e, "RetryCount")
    halt = _opt(e, "HaltTesting")
    return ActionBlockInstance(
        group_name=_req(e, "ActionBlockGroupName"), instance_name=_req(e, "ActionBlockInstanceName"),
        block_type=_req(e, "ActionBlockType"), description=_opt(e, "Description"),
        retry_count=int(retry.strip() or "0") if retry is not None else None,   # empty: the schema's default
        halt_testing=_bool(halt) if halt is not None else None)


def _child(e: etree._Element, name: str) -> etree._Element:
    child = e.find(name)
    assert child is not None, f"{name} missing from a file the schema accepted"
    return child


def _req(e: etree._Element, name: str) -> str:
    return text_of(_child(e, name))


def _opt(e: etree._Element, name: str) -> str | None:
    child = e.find(name)
    return None if child is None else text_of(child)


def _bool(text: str, default: bool = False) -> bool:
    """An empty element with a default in the schema has that default."""
    return text.strip() in ("true", "1") if text.strip() else default


def _double(text: str | None) -> float | None:
    """The TestTime elements default to 0 in the schema, so an empty one is 0."""
    if text is None:
        return None
    value = text.strip() or "0"
    return float({"INF": "inf", "-INF": "-inf", "NaN": "nan"}.get(value, value))


# ---------------------------------------------------------------- writing


def sequence_to_xml(model: ArrayOfTestSequence) -> bytes:
    """The file's bytes. Raises SequenceFileError if the schema wouldn't accept them."""
    root = etree.Element("ArrayOfTestSequence")
    if model.folder_id is not None:
        root.set("FolderID", model.folder_id)
    if model.version is not None:
        root.set("version", model.version)
    for sequence in model.sequences:
        _write_sequence(etree.SubElement(root, "TestSequence"), sequence)
    etree.indent(root, space="  ")   # changes only whitespace-only text, so the env-preset table is kept
    data = b'<?xml version="1.0" encoding="utf-8"?>\n' + etree.tostring(root, encoding="utf-8", pretty_print=True)
    issues, _ = schema_issues(data)
    if issues:
        raise SequenceFileError(issues)
    return data


def write_sequence(model: ArrayOfTestSequence, path: str | os.PathLike[str]) -> None:
    write_atomically(Path(path), sequence_to_xml(model))


def write_atomically(path: Path, data: bytes) -> None:
    """Write through a temporary file in the same folder, then replace: never a half-written file."""
    fd, temp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


def _write_sequence(e: etree._Element, s: TestSequence) -> None:
    _add(e, "TestSequenceName", s.name)
    _add(e, "DUT_Position", str(s.dut_position))
    _add(e, "DUT_enabled", _xbool(s.dut_enabled))
    for group in s.groups:
        g = etree.SubElement(e, "TestGroup")
        _add(g, "TestGroupName", group.name)
        _add(g, "TestGroupSelected", _xbool(group.selected) if group.selected is not None else None)
        instances = etree.SubElement(g, "TestInstanceList")
        for instance in group.instances:
            _write_instance(etree.SubElement(instances, "TestInstance"), instance)
    c = etree.SubElement(e, "Conditions")
    preset = _add(c, "env-preset", s.conditions.env_preset.text)
    preset.set("name", s.conditions.env_preset.name)
    if s.conditions.env_preset.soak_time_min is not None:
        preset.set("soak-time-min", s.conditions.env_preset.soak_time_min)
    _add(c, "release_dir", s.conditions.release_dir)
    _add(c, "action_block_dir", s.conditions.action_block_dir)
    if s.limit is not None:
        _add(etree.SubElement(e, "Limit"), "limit_file", s.limit.limit_file)
    _add(e, "DUT_type", s.dut_type)
    _add(e, "Comments", s.comments)


def _write_instance(e: etree._Element, i: TestInstance) -> None:
    _add(e, "TestInstanceGroupName", i.group_name)
    _add(e, "TestInstanceName", i.name)
    _add(e, "TestType", i.test_type)
    _add(e, "TestTypeGUID", i.type_guid)
    _add(e, "TestSelected", _xbool(i.selected))
    _add(e, "Description", i.description)
    _add(e, "TestTime_secs", _xdouble(i.time_secs))
    _add(e, "TestTime_mins", _xdouble(i.time_mins))
    _add(e, "TestTime_hours", _xdouble(i.time_hours))
    lists = dict(i.deprecated_lists)
    for name in DEPRECATED_LISTS[:3]:
        _add(e, name, lists.get(name))
    _add(e, "UseExcludeList", _xbool(i.use_exclude_list) if i.use_exclude_list is not None else None)
    for name in DEPRECATED_LISTS[3:]:
        _add(e, name, lists.get(name))
    if i.action_blocks is not None:
        blocks = etree.SubElement(e, "ActionBlockInstanceList")
        for b in i.action_blocks:
            be = etree.SubElement(blocks, "ActionBlockInstance")
            _add(be, "ActionBlockGroupName", b.group_name)
            _add(be, "ActionBlockInstanceName", b.instance_name)
            _add(be, "Description", b.description)
            _add(be, "ActionBlockType", b.block_type)
            _add(be, "RetryCount", str(b.retry_count) if b.retry_count is not None else None)
            _add(be, "HaltTesting", _xbool(b.halt_testing) if b.halt_testing is not None else None)
    _add(e, "PHYName", i.phy_name)
    _add(e, "Exclude", i.exclude)
    _add(e, "Include", i.include)
    if i.overrides is not None:
        o = etree.SubElement(e, "TestInstanceOverrides")
        for p in i.overrides:
            pe = etree.SubElement(o, "prop")
            if p.value is not None:
                pe.set("value", p.value)
            if p.name is not None:
                pe.set("name", p.name)


def _add(parent: etree._Element, name: str, text: str | None) -> etree._Element:
    if text is None:
        return parent
    child = etree.SubElement(parent, name)
    child.text = text
    return child


def _xbool(value: bool) -> str:
    return "true" if value else "false"


def _xdouble(value: float | None) -> str | None:
    if value is None:
        return None
    if value != value:
        return "NaN"
    if value in (float("inf"), float("-inf")):
        return "INF" if value > 0 else "-INF"
    return repr(value)


# ---------------------------------------------------------------- messages


def _path(xpath: str | None) -> str:
    """`/ArrayOfTestSequence/TestSequence/TestGroup[2]/…` as `TestSequence[0].TestGroup[1].…` (counting from 0)."""
    if not xpath:
        return ""
    parts = [p for p in xpath.split("/") if p][1:]   # the root is the file
    out = []
    for part in parts:
        m = re.fullmatch(r"(.+)\[(\d+)\]", part)
        out.append(f"{m.group(1)}[{int(m.group(2)) - 1}]" if m else part)
    return ".".join(out)
