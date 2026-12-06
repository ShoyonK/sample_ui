"""A registers.watch subscription, shared by the watch list and the data logger."""

from __future__ import annotations

from typing import List, Optional

from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError
from sibench_ui.gateway.port import RegistersPort
from sibench_ui.shared.error_presenter import ErrorPresenter
from sibench_ui.state.station import StationState

# registers.watch accepts interval_s from 0.1 to 60 (API doc, registers domain)
WATCH_MIN_S = 0.1
WATCH_MAX_S = 60.0


class WatchSubscription:
    """At most one registers.watch subscription; start() replaces the previous one.

    It counts as active from start() on, while registers.watch is still out, so a second change made meanwhile
    (e.g. removing several rows) restarts it rather than seeing it stopped. An answer to a start that was since
    stopped or replaced is unwatched rather than adopted.
    """

    def __init__(self, gateway: RegistersPort, state: StationState, errors: ErrorPresenter) -> None:
        self._gateway = gateway
        self._state = state
        self._errors = errors
        self.sub_id: Optional[str] = None
        self.position = 0   # the DUT the subscription watches, from start()
        self._starting = False
        self._generation = 0   # bumped by every start/stop/forget; an answer from an older one is stale

    @property
    def active(self) -> bool:
        return self.sub_id is not None or self._starting

    def start(self, registers: List[str], interval_s: float, context: str) -> Call[str]:
        self.stop()
        generation = self._generation
        self._starting = True
        self.position = self._state.position

        def started(sub_id: str) -> None:
            if generation != self._generation:
                self._gateway.unwatch(sub_id)
                return
            self._starting, self.sub_id = False, sub_id

        def failed(error: ApiError) -> None:
            if generation == self._generation:
                self._starting = False
                self._errors.present(error, context)

        return self._gateway.watch(self._state.position, registers, interval_s).then(started, failed)

    def stop(self) -> None:
        sub_id = self.sub_id
        self.forget()
        if sub_id:
            self._gateway.unwatch(sub_id)

    def dropped(self, position: int) -> bool:
        """DUT `position` disconnected: forgets the subscription if it watches that DUT (the station ended it).
        Returns whether it did; another DUT's disconnect leaves it running."""
        if self.active and position == self.position:
            self.forget()
            return True
        return False

    def forget(self) -> None:
        """The station dropped the subscription (e.g. DUT disconnect); don't unwatch it."""
        self._generation += 1
        self.sub_id, self._starting = None, False
