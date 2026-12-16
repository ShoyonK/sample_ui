"""A demo test workspace: a few suites of instance files, as a station's tests.list would report them.

Used by the in-memory fakes of the harness front ends until protocol 3's client exists."""

from __future__ import annotations

import hashlib
from typing import Dict, List, Tuple

from bench_kit.call import Call
from station_protocol.errors import ApiError, ErrorCode
from harness_api.workspace import InstanceFile, InstanceSummary, Workspace, instance_issues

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
    ("RADIO", "System.Collections.Generic.List`1[System.Double]", "DUT_Frequency_Hz", "[2402e6, 2440e6, 2480e6]"),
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


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class DemoWorkspace:
    """Implements WorkspacePort in memory over the demo instances."""

    def __init__(self) -> None:
        summaries, self._texts = demo_instances()
        self._summaries = {s.name: s for s in summaries}

    def list_tests(self) -> Call[Workspace]:
        return Call.succeeded(Workspace(ROOT, True, tuple(self._summaries.values())))

    def read_instance(self, name: str) -> Call[InstanceFile]:
        text = self._texts.get(name)
        if text is None:
            return Call.failed(ApiError(ErrorCode.NOT_FOUND, f"no instance {name}"))
        return Call.succeeded(InstanceFile(name, text, instance_issues(name, text), sha256(text)))
