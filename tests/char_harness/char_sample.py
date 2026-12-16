"""Helpers for the editor's tests: the sample sequence with its tests' inputs read from the demo workspace,
as the app has it. (pytest puts this folder on the path; conftest.py turns `sample` into the `seq` fixture.)"""
from dataclasses import astuple

from char_harness.model import SAMPLE_TESTS, Sequence, sample_sequence
from char_harness.workspace import WorkspaceService
from harness_api.demo import DemoWorkspace

# the sample's tests, by what they are
RX, RX2, TX, TX2, PMON, TEMP, DEBUG = (name for name, _, _ in SAMPLE_TESTS)

# inputs every demo instance declares (harness_api.demo.PROPS)
AVG = "MEAS_SETTINGS.DC_meas_AvgNum"          # System.Int32, default 20
FREQS = "RADIO.DUT_Frequency_Hz"              # List`1[System.Double], default [2402e6, 2440e6, 2480e6]
PHY = "RADIO.PHY"                             # System.String
AUTORANGE = "MEAS_SETTINGS.DMM_AutoRange"     # System.Boolean


def with_inputs(seq: Sequence) -> Sequence:
    WorkspaceService(DemoWorkspace()).load_inputs(seq, lambda: None)   # the demo answers at once
    return seq


def sample() -> Sequence:
    return with_inputs(sample_sequence())


def plan(seq: Sequence) -> tuple:
    """Everything the editor keeps about a sequence except the inputs, which come from the workspace."""
    return (seq.name, seq.defaults, [astuple(c) for c in seq.conditions],
            [(t.name, t.tag, t.description) for t in seq.tests], [astuple(r) for r in seq.rules],
            seq.overrides, seq.split_overrides, seq.rails, seq.cell_settings, [astuple(s) for s in seq.sweeps],
            seq.release_dir)
