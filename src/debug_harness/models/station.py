"""What the station says about a position, and the events it sends (HARNESS_API.md sections 9 and 10)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

from debug_harness.models.tests import RunResult, StepResult
from station_protocol.errors import ApiError

IDLE, EXECUTING, ABORTING = "idle", "executing", "aborting"
OPENING, OPEN, CLOSING = "opening", "open", "closing"


@dataclass(frozen=True)
class SessionFacts:
    state: str                     # opening | open | closing
    session_id: str = ""           # the station's id for this session, from session.open until it ends
    powered_by_session: bool = False
    connected_by_session: bool = False


@dataclass(frozen=True)
class PositionFacts:
    position: int
    dut_connected: bool = False
    activity: str = IDLE            # idle | executing | aborting
    activity_id: str = ""
    activity_kind: str = ""         # session_open | session_close | run | run_once
    fault: str = ""                 # "" or the cause, e.g. runner_crashed
    session: Optional[SessionFacts] = None


@dataclass(frozen=True)
class StationInfo:
    name: str
    release: str
    protocol: int


@dataclass(frozen=True)
class StatusChanged:
    positions: Tuple[PositionFacts, ...]


@dataclass(frozen=True)
class ActivityProgress:
    activity_id: str
    kind: str                       # setup | condition | step_started | step_finished | cleanup
    message: str = ""
    step: int = 0
    total: int = 0
    step_id: str = ""
    result: Optional[StepResult] = None


@dataclass(frozen=True)
class ActivityFinished:
    activity_id: str
    ok: bool
    result: Optional[RunResult] = None
    error: Optional[ApiError] = None


@dataclass(frozen=True)
class LogLine:
    text: str
    stream: str = "stdout"          # stdout | stderr | harness
    activity_id: str = ""
