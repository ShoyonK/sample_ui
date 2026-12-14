"""The state label the window shows (REQUIREMENTS.md section 8), and what each action needs (H-RUN-1).

Both come from the station's facts for the position, plus two things only the GUI knows: whether the draft
configuration is valid, and whether a recover call is in flight. Pure functions, so the rules are tested alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

from debug_harness.models.station import ABORTING, CLOSING, EXECUTING, IDLE, OPEN, OPENING, PositionFacts

UNCONFIGURED, READY, INITIALIZING, INITIALIZED, RUNNING, CANCELLING, FAILED, RECOVERING, SHUTTING_DOWN = (
    "Unconfigured", "Ready", "Initializing", "Initialized", "Running", "Cancelling", "Failed", "Recovering",
    "Shutting down")
DISCONNECTED = "Not connected"

# the StatusPill level for each label: ok, busy, warn, danger
LEVELS = {UNCONFIGURED: "warn", READY: "ok", INITIALIZING: "busy", INITIALIZED: "ok", RUNNING: "busy",
          CANCELLING: "warn", FAILED: "danger", RECOVERING: "busy", SHUTTING_DOWN: "busy", DISCONNECTED: "warn"}

RUN_KINDS = ("run", "run_once")


@dataclass(frozen=True)
class Situation:
    """Everything the label and the action rules depend on."""
    connected: bool                    # the link to the station is up
    facts: Optional[PositionFacts]     # the selected position's facts; None before the first status
    config_valid: bool
    recovering: bool = False


def state_label(s: Situation) -> str:
    if not s.connected or s.facts is None:
        return DISCONNECTED
    facts = s.facts
    if s.recovering:
        return RECOVERING
    if facts.fault:
        return FAILED
    session = facts.session.state if facts.session else ""
    if facts.activity_kind in RUN_KINDS and facts.activity == ABORTING:
        return CANCELLING
    if facts.activity_kind in RUN_KINDS and facts.activity == EXECUTING:
        return RUNNING
    if session == OPENING or facts.activity_kind == "session_open":
        return INITIALIZING
    if session == CLOSING or facts.activity_kind == "session_close":
        return SHUTTING_DOWN
    if session == OPEN:
        return INITIALIZED
    return READY if s.config_valid else UNCONFIGURED


# ---- what each action needs ------------------------------------------------------------------------------

@dataclass(frozen=True)
class Allowed:
    ok: bool
    why_not: str = ""      # shown as the disabled button's tooltip (H-UI-5)


YES = Allowed(True)


def _blocked(s: Situation, needs: Tuple[str, ...]) -> Optional[Allowed]:
    """The first need the situation doesn't meet, as words; None when it meets them all."""
    if not s.connected or s.facts is None:
        return Allowed(False, "Not connected to the station")
    facts = s.facts
    has_session = facts.session is not None and facts.session.state == OPEN
    for need in needs:
        if need == "config" and not s.config_valid:
            return Allowed(False, "Fix the configuration on Setup first")
        if need == "no_fault" and facts.fault:
            return Allowed(False, f"The position has a fault ({facts.fault}): recover it first")
        if need == "idle" and facts.activity != IDLE:
            return Allowed(False, "Wait until the current activity ends")
        if need == "session" and not has_session:
            return Allowed(False, "Needs an open session")
        if need == "no_session" and facts.session is not None:
            return Allowed(False, "A session is open: close it first")
        if need == "fault" and not facts.fault:
            return Allowed(False, "Only after a fault")
        if need == "dut" and not facts.dut_connected:
            return Allowed(False, "The DUT isn't connected")
        if need == "run" and not (facts.activity_kind in RUN_KINDS and facts.activity == EXECUTING):
            return Allowed(False, "No run in progress")
    return None


def can_open_session(s: Situation) -> Allowed:
    return _blocked(s, ("config", "no_fault", "idle", "no_session")) or YES


def can_close_session(s: Situation) -> Allowed:
    return _blocked(s, ("session", "idle")) or YES


def can_run_in_session(s: Situation) -> Allowed:
    return _blocked(s, ("session", "no_fault", "idle")) or YES


def can_run_once(s: Situation) -> Allowed:
    return _blocked(s, ("config", "no_fault", "idle", "no_session")) or YES


def can_refresh_firmware(s: Situation) -> Allowed:
    return _blocked(s, ("session", "idle")) or YES


def can_disconnect_dut(s: Situation) -> Allowed:
    """While the DUT is connected, and a test may be running (H-EXT-2 warns it may fail), but not while the
    position is being set up, cleaned up, recovered or refreshed: it's never used in place of cleanup."""
    blocked = _blocked(s, ("dut",))
    if blocked is not None:
        return blocked
    facts = s.facts
    assert facts is not None
    session = facts.session.state if facts.session else ""
    if s.recovering:
        return Allowed(False, "Wait until the recovery ends")
    if session in (OPENING, CLOSING) or (facts.activity != IDLE and facts.activity_kind not in RUN_KINDS):
        return Allowed(False, "Wait until the current activity ends")
    return YES


def can_open_sibench(s: Situation) -> Allowed:
    return _blocked(s, ("session",)) or YES


def can_abort(s: Situation) -> Allowed:
    return _blocked(s, ("run",)) or YES


def can_recover(s: Situation) -> Allowed:
    if s.recovering:
        return Allowed(False, "Recovering")
    return _blocked(s, ("fault",)) or YES
