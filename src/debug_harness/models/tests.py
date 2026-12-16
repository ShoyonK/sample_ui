"""Test instances, plans and run results (HARNESS_API.md section 3)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

# The workspace types are the harness API's, shared with the characterization harness
from harness_api.workspace import UNCHANGED_FILE, InstanceFile, InstanceSummary, Issue, Workspace

PASSED, FAILED, ERROR, SKIPPED, CANCELLED, INTERRUPTED = (
    "passed", "failed", "error", "skipped", "cancelled", "interrupted")
SUCCEEDED, COMPLETED_WITH_FAILURES, RUN_FAILED, RUN_CANCELLED, RUN_INTERRUPTED = (
    "succeeded", "completed_with_failures", "failed", "cancelled", "interrupted")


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

__all__ = ["UNCHANGED_FILE", "InstanceFile", "InstanceSummary", "Issue", "Workspace"]
