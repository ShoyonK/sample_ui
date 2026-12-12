"""core/states: the state label (REQUIREMENTS section 8) and the requires rules with their reasons (H-RUN-1,
H-UI-5)."""

from __future__ import annotations

import pytest

from debug_harness.core import states
from debug_harness.core.states import Situation
from debug_harness.models.station import ABORTING, EXECUTING, PositionFacts, SessionFacts

IDLE = PositionFacts(1)
OPEN = PositionFacts(1, dut_connected=True, session=SessionFacts("open"))


def at(facts=IDLE, valid=True, connected=True, recovering=False):
    return Situation(connected, facts, valid, recovering)


@pytest.mark.parametrize("situation, label", [
    (at(connected=False), states.DISCONNECTED),
    (at(facts=None), states.DISCONNECTED),
    (at(valid=False), states.UNCONFIGURED),
    (at(), states.READY),
    (at(PositionFacts(1, activity=EXECUTING, activity_kind="session_open", session=SessionFacts("opening"))),
     states.INITIALIZING),
    (at(OPEN), states.INITIALIZED),
    (at(PositionFacts(1, activity=EXECUTING, activity_kind="run", session=SessionFacts("open"))), states.RUNNING),
    (at(PositionFacts(1, activity=EXECUTING, activity_kind="run_once")), states.RUNNING),
    (at(PositionFacts(1, activity=ABORTING, activity_kind="run", session=SessionFacts("open"))), states.CANCELLING),
    (at(PositionFacts(1, activity=EXECUTING, activity_kind="session_close", session=SessionFacts("closing"))),
     states.SHUTTING_DOWN),
    (at(PositionFacts(1, fault="tripped")), states.FAILED),
    (at(PositionFacts(1, fault="tripped"), recovering=True), states.RECOVERING),
])
def test_the_label_follows_the_facts(situation, label):
    assert states.state_label(situation) == label
    assert states.LEVELS[label] in ("ok", "busy", "warn", "danger")


def test_opening_a_session_needs_a_valid_config_and_an_idle_position_without_a_session():
    assert states.can_open_session(at()).ok
    assert states.can_open_session(at(valid=False)).why_not == "Fix the configuration on Setup first"
    assert states.can_open_session(at(OPEN)).why_not == "A session is open: close it first"
    assert "recover" in states.can_open_session(at(PositionFacts(1, fault="x"))).why_not


def test_run_test_needs_the_open_session_and_run_once_needs_none():
    assert states.can_run_in_session(at(OPEN)).ok
    assert states.can_run_in_session(at()).why_not == "Needs an open session"
    assert states.can_run_once(at()).ok
    assert not states.can_run_once(at(OPEN)).ok


def test_nothing_starts_while_an_activity_runs():
    busy = PositionFacts(1, activity=EXECUTING, activity_kind="run", session=SessionFacts("open"))
    for rule in (states.can_run_in_session, states.can_close_session):
        assert rule(at(busy)).why_not == "Wait until the current activity ends"


def test_cancel_only_while_a_run_executes():
    assert states.can_abort(at(PositionFacts(1, activity=EXECUTING, activity_kind="run"))).ok
    assert not states.can_abort(at(PositionFacts(1, activity=EXECUTING, activity_kind="session_open"))).ok
    assert not states.can_abort(at(OPEN)).ok


def test_recover_only_after_a_fault_and_not_twice():
    faulted = PositionFacts(1, fault="tripped")
    assert states.can_recover(at(faulted)).ok
    assert states.can_recover(at()).why_not == "Only after a fault"
    assert not states.can_recover(at(faulted, recovering=True)).ok


def test_every_rule_says_why_when_disconnected():
    for rule in (states.can_open_session, states.can_close_session, states.can_run_in_session,
                 states.can_run_once, states.can_abort, states.can_recover):
        assert rule(at(connected=False)).why_not == "Not connected to the station"
