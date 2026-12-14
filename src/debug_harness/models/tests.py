"""Test instances, plans and run results (HARNESS_API.md section 3)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

PASSED, FAILED, ERROR, SKIPPED, CANCELLED, INTERRUPTED = (
    "passed", "failed", "error", "skipped", "cancelled", "interrupted")
SUCCEEDED, COMPLETED_WITH_FAILURES, RUN_FAILED, RUN_CANCELLED, RUN_INTERRUPTED = (
    "succeeded", "completed_with_failures", "failed", "cancelled", "interrupted")


@dataclass(frozen=True)
class Issue:
    path: str
    code: str
    message: str
    severity: str = "error"      # error | warning | info
    line: int = 0                # for a file: the 1-based line, 0 when it has none


@dataclass(frozen=True)
class InstanceSummary:
    name: str                    # TestInstanceName, e.g. T.GpPmonTest.01.LPW.0001.0000.0000.0000
    test_class: str
    suite: str                   # the suite folder it's in, e.g. gp_test_suite
    group: str                   # the folder under the suite, e.g. lpw ("" when the class sits in the suite)
    dut_name: str
    description: str
    path: str                    # where it is, for display


@dataclass(frozen=True)
class Workspace:
    root: str
    ok: bool
    instances: Tuple[InstanceSummary, ...]
    issues: Tuple[Issue, ...] = ()


@dataclass(frozen=True)
class RailValue:
    name: str
    voltage_v: float
    current_limit_a: float


@dataclass(frozen=True)
class Condition:
    temperature_c: float
    soak_s: float
    simulated: bool              # the chamber is simulated: no physical temperature change
    rails: Tuple[RailValue, ...] = ()


@dataclass(frozen=True)
class InstanceHash:
    """An instance file as the GUI read it: resolve refuses a plan made from a file that changed since
    (hash_mismatch)."""
    name: str
    sha256: str


AS_LISTED = "minimize_nothing"     # the plan's order (OrderStrategy): conditions as the table lists them

Overrides = Tuple[Tuple[str, str], ...]     # an instance's overrides in a sequence: (SECTION.name, value), in order


@dataclass(frozen=True)
class Step:
    step_id: str
    ordinal: int
    instance: str
    test_class: str
    substituted_by: str = ""     # the instance the simulation policy runs instead, or ""
    overrides: Overrides = ()    # the inputs the sequence sets for this step, over the instance file's


@dataclass(frozen=True)
class Plan:
    plan_id: str
    kind: str                    # session | one_shot
    position: int
    condition: Condition
    steps: Tuple[Step, ...]
    stop_on_failure: bool
    rails_applied: bool          # the condition's rails go to the supplies, or are only recorded (A-5)
    simulated_dut: bool
    issues: Tuple[Issue, ...] = ()
    dut_config: str = ""         # the config files the station resolved ("" asked = its default), for display
    station_config: str = ""
    order: str = AS_LISTED
    session_id: str = ""         # a session plan's session: it runs in that one only

    @property
    def runnable(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)


@dataclass(frozen=True)
class Failure:
    phase: str
    exception_type: str
    message: str
    traceback_ref: str


@dataclass(frozen=True)
class StepResult:
    step_id: str
    status: str
    started: float = 0.0
    finished: float = 0.0
    failure: Optional[Failure] = None


@dataclass(frozen=True)
class CleanupStep:
    step: str
    ok: bool
    message: str = ""


@dataclass(frozen=True)
class RunResult:
    plan_id: str
    outcome: str
    steps: Tuple[StepResult, ...]
    cleanup: Tuple[CleanupStep, ...] = ()
    log_path: str = ""
    dropped_output_lines: int = 0
    setup_failure: str = ""      # the set-up step that failed, when the outcome is "failed"


@dataclass(frozen=True)
class InstanceFile:
    """An instance file's text, its SHA-256 (H-XML-4) and the problems the library found in it (HARNESS_API.md
    section 4)."""
    name: str
    text: str
    issues: Tuple[Issue, ...] = ()
    sha256: str = ""


# save_instance refused because the file changed since it was read: wrong_state with this `missing` tag, and the
# file's SHA-256 on disk as `sha256` (HARNESS_API.md A-12)
UNCHANGED_FILE = "unchanged_file"
