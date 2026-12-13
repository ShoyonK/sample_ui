"""Test instance files: `Root/TESTS/TEST` with its attributes and sections of typed `prop`s.

No schema for them has been seen, so the structure is checked here: one `TEST`, the attributes the runner relies
on, and props with a name, a type and a value that parses as that type (values.py). Problems carry their line.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

from test_sequence.issues import Issue, SequenceFileError, Severity, has_errors
from test_sequence.values import parse_value
from test_sequence.xmlparse import as_bytes, parser, source_lines, syntax_message

SECTIONS = ("TEST_PROPERTIES", "MEAS_SETTINGS", "RADIO", "HW_CONFIG")
# Instances of this style keep their inputs in a Python module that only the station can import (Q-8).
PYTHON_INPUTS = ("class_definition", "test_input_instance", "test_inputs_module")


@dataclass(frozen=True)
class InstanceProp:
    name: str
    type_name: str
    value: str
    line: int | None = None


@dataclass(frozen=True)
class InstanceSection:
    name: str
    props: tuple[InstanceProp, ...]

    def prop(self, name: str) -> InstanceProp | None:
        return next((p for p in self.props if p.name == name), None)


@dataclass(frozen=True)
class InstanceFile:
    attributes: tuple[tuple[str, str], ...]
    sections: tuple[InstanceSection, ...]

    def attribute(self, name: str) -> str | None:
        return dict(self.attributes).get(name)

    @property
    def test_name(self) -> str | None:
        return self.attribute("test_name")

    @property
    def test_class(self) -> str | None:
        return self.attribute("test_class")

    def section(self, name: str) -> InstanceSection | None:
        return next((s for s in self.sections if s.name == name), None)

    @property
    def inputs_in_python(self) -> bool:
        props = self.section("TEST_PROPERTIES")
        return props is not None and props.prop("test_inputs_module") is not None


def check_instance(data: str | bytes, file_name: str | None = None) -> tuple[InstanceFile | None, tuple[Issue, ...]]:
    """The file and every problem in it. The file is None when its structure is too broken to read."""
    raw = as_bytes(data)
    try:
        root = etree.fromstring(raw, parser())
    except etree.XMLSyntaxError as e:
        return None, (Issue("error", "", syntax_message(e), e.lineno),)
    issues: list[Issue] = []
    lines = source_lines(raw, root)

    def add(severity: Severity, path: str, message: str, element: etree._Element | None) -> None:
        line = _start_line(lines, element) if element is not None else None
        issues.append(Issue(severity, path, message, line))

    if root.tag != "Root":
        add("error", "", f"The root element must be Root, not {root.tag}", root)
        return None, tuple(issues)
    tests = root.findall("TESTS")
    if len(tests) != 1:
        add("error", "Root", "Root must hold one TESTS element", root)
        return None, tuple(issues)
    test_elements = tests[0].findall("TEST")
    if len(test_elements) != 1:
        add("error", "TESTS", "TESTS must hold exactly one TEST element", tests[0])
        return None, tuple(issues)
    test = test_elements[0]
    for name in ("test_name", "test_class"):
        if not test.get(name):
            add("error", "TEST", f"TEST needs a {name} attribute", test)

    sections: list[InstanceSection] = []
    section_names: set[str] = set()
    for child in test:
        if not isinstance(child.tag, str):
            continue   # comments and processing instructions
        if child.tag in section_names:
            add("warning", f"TEST.{child.tag}", f"{child.tag} appears more than once; only the first is read here", child)
        section_names.add(child.tag)
        if child.tag not in SECTIONS:
            add("warning", f"TEST.{child.tag}", f"{child.tag} isn't a section the runner reads ({', '.join(SECTIONS)})", child)
        props: list[InstanceProp] = []
        seen: set[str] = set()
        for p in child:
            if not isinstance(p.tag, str):
                continue
            path = f"TEST.{child.tag}"
            if p.tag != "prop":
                add("error", path, f"{child.tag} may hold only prop elements, not {p.tag}", p)
                continue
            name, type_name, value = p.get("name"), p.get("type"), p.get("value")
            if not name:
                add("error", path, "A prop needs a name", p)
                continue
            path = f"{path}.{name}"
            if name in seen:
                add("error", path, f"{name} appears more than once in {child.tag}", p)
            seen.add(name)
            if not type_name or value is None:
                add("error", path, f"{name} needs a type and a value", p)
                continue
            parsed = parse_value(type_name, value)
            if not parsed.known:
                add("warning", path, f"{type_name} isn't a type the library knows; the value is kept as text", p)
            elif parsed.error:
                add("error", path, f"{name}: {parsed.error}", p)
            props.append(InstanceProp(name, type_name, value, _start_line(lines, p)))
        sections.append(InstanceSection(child.tag, tuple(props)))

    instance = InstanceFile(tuple((str(k), str(v)) for k, v in test.attrib.items()), tuple(sections))
    test_name, test_class = instance.test_name, instance.test_class
    if test_name and test_class:
        parts = test_name.split(".")
        if len(parts) < 2 or parts[0] != "T" or parts[1] != test_class:
            add("error", "TEST", f"test_name must have the form T.{test_class}.…; the runner takes the class from "
                                 "its second part", test)
    if file_name and test_name and Path(file_name).stem != test_name:
        add("warning", "TEST", f"The file is named {Path(file_name).name}, but test_name is {test_name}", test)
    return instance, tuple(issues)


def _start_line(lines: list[str], element: etree._Element) -> int | None:
    """The line an element's start tag begins on. lxml gives the line where the start tag ends."""
    end = element.sourceline
    if end is None:
        return None
    tag = f"<{element.tag}"
    for number in range(min(end, len(lines)), 0, -1):
        if tag in lines[number - 1]:
            return number
    return end


def read_instance(path: str | os.PathLike[str]) -> InstanceFile:
    instance, issues = check_instance(Path(path).read_bytes(), str(path))
    if instance is None or has_errors(issues):
        raise SequenceFileError(issues)
    return instance
