"""The fake's test workspace: a few suites of instance files, as the station's tests.list would report them."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Dict, List, Tuple
from xml.parsers import expat

from debug_harness.models.tests import InstanceSummary, Issue

ROOT = r"C:\bench\workspaces\six_rf_workspace"

# suite, group ("" = classes sit in the suite), test class, instance numbers, DUT, description
_LAYOUT: List[Tuple[str, str, str, Tuple[int, ...], str, str]] = [
    ("gp_test_suite", "", "GpPmonTest", (1,), "LPW", "Power monitor"),
    ("gp_test_suite", "", "GpTempSensorTest", (1, 2), "LPW", "Temperature sensor"),
    ("rx_block_test_suite", "lpw", "RxLpwAdcSnrTest", (1,), "LPW", "ADC SNR"),
    ("rx_block_test_suite", "lpw", "RxLpwAgcOptimizeTest", (1, 2), "LPW", "AGC optimize"),
    ("rx_block_test_suite", "lpw", "RxLpwAgcSweepTest", (1,), "LPW", "AGC sweep"),
    ("rx_block_test_suite", "lpw", "RxLpwGroupDelayTest", (1,), "LPW", "Group delay"),
    ("tx_test_suite", "", "TxPowerTest", (1,), "HPW", "Output power"),
    ("tx_test_suite", "", "TxSpuriousTest", (1,), "HPW", "Spurious emissions"),
]

PROPS = [
    ("MEAS_SETTINGS", "System.Boolean", "DMM_AutoRange", "True"),
    ("MEAS_SETTINGS", "System.Int32", "DC_meas_AvgNum", "20"),
    ("MEAS_SETTINGS", "System.Int32", "DC_meas_Delay_ms", "1000"),
    ("RADIO", "System.String", "PHY", "PHY_Bluetooth_1M_prod"),
    ("RADIO", "System.Collections.Generic.Dictionary[System.String,System.Object]", "overrides", ""),
]


def instance_name(test_class: str, number: int, dut: str) -> str:
    return f"T.{test_class}.{number:02d}.{dut}.0001.0000.0000.0000"


def demo_instances() -> Tuple[Tuple[InstanceSummary, ...], Dict[str, str]]:
    """The instances and the text of each instance file."""
    summaries, texts = [], {}
    for suite, group, test_class, numbers, dut, description in _LAYOUT:
        for number in numbers:
            name = instance_name(test_class, number, dut)
            folder = "\\".join(p for p in ("tests", "series_six", suite, group, test_class) if p)
            summaries.append(InstanceSummary(name, test_class, suite, group, dut, description,
                                             f"{folder}\\{name}.xml"))
            texts[name] = instance_xml(name, test_class, description)
    return tuple(summaries), texts


def instance_xml(name: str, test_class: str, description: str) -> str:
    sections: Dict[str, List[str]] = {}
    for section, type_name, prop, value in PROPS:
        sections.setdefault(section, []).append(
            f'      <prop type="{type_name}" value="{value}" name="{prop}" />')
    body = "\n".join(f"    <{s}>\n" + "\n".join(lines) + f"\n    </{s}>" for s, lines in sections.items())
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<Root>\n  <TESTS>\n'
            f'  <TEST test_name="{name}" test_class="{test_class}" description="{description}">\n'
            f"{body}\n  </TEST>\n  </TESTS>\n</Root>\n")


def check_instance_text(name: str, text: str) -> Tuple[Issue, ...]:
    """What the library would say about an instance file: XML that doesn't parse, and values that don't parse as
    their declared type, each at its line."""
    props: List[Tuple[int, Dict[str, str]]] = []     # each <prop>'s line and attributes, in any order or quotes
    parser = expat.ParserCreate()
    parser.StartElementHandler = lambda tag, attrs: (props.append((parser.CurrentLineNumber, attrs))
                                                     if tag == "prop" else None)
    try:
        parser.Parse(text.encode("utf-8"), True)
    except expat.ExpatError as exc:
        return (Issue(name, "bad_xml", f"Not well-formed XML: {expat.errors.messages[exc.code]}",
                      line=exc.lineno),)
    issues = []
    for number, attrs in props:
        type_name, value, prop = attrs.get("type", ""), attrs.get("value", ""), attrs.get("name", "")
        if not _parses(type_name, value):
            issues.append(Issue(name, "bad_value", f"{prop}: {value!r} is not {_KIND.get(type_name, type_name)}",
                                line=number))
    return tuple(issues)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


_KIND = {"System.Int32": "a whole number", "System.Boolean": "True or False", "System.Double": "a finite number"}


def _parses(type_name: str, value: str) -> bool:
    if type_name == "System.Int32":
        return re.fullmatch(r"[+-]?\d+", value) is not None
    if type_name == "System.Boolean":
        return value in ("True", "False", "true", "false")
    if type_name == "System.Double":
        try:
            return math.isfinite(float(value))     # NaN and infinity are not limits a test can use
        except ValueError:
            return False
    return True
