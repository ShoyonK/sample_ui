"""The Situation (core/states.py) for the working position, from the station state and the Setup draft."""

from __future__ import annotations

from debug_harness.core.states import Situation
from debug_harness.domains.setup.service import ConfigService
from debug_harness.state.station import StationState


def situation(state: StationState, config: ConfigService) -> Situation:
    return Situation(state.connected, state.facts, config.config is not None, state.recovering)
