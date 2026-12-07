"""ChamberService (req 29): set the temperature, poll the live reading, wait for it to stabilize.

Polling runs only while someone is looking (the Instruments page is visible). "Wait for stable" is an
instrument activity, so it reports progress and can be aborted. Nothing persists (req 29 "No Persistence").
"""

from __future__ import annotations

from typing import List, Optional

from sibench_ui.core.observable import Event
from sibench_ui.domains.instruments.bench import InstrumentBench, InstrumentService
from sibench_ui.domains.logs.service import LogService
from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError, ErrorCode
from sibench_ui.gateway.port import InstrumentsPort
from sibench_ui.gateway.scheduler import Handle, Scheduler
from sibench_ui.models.station import ActivityFinished, ActivityProgress, ChamberReading
from sibench_ui.shared.error_presenter import ErrorPresenter
from sibench_ui.state.station import StationState

HISTORY = 120   # readings kept for the trend line


class ChamberService(InstrumentService):
    """The temperature chamber: polled reading and trend, setpoint, and the wait-for-stable activity."""

    KIND = "chamber"

    def __init__(self, gateway: InstrumentsPort, state: StationState, bench: InstrumentBench, errors: ErrorPresenter,
                 log: LogService, scheduler: Scheduler) -> None:
        super().__init__(state, bench)
        self._gateway = gateway
        self._errors = errors
        self._log = log
        self._scheduler = scheduler
        self.reading: Optional[ChamberReading] = None
        self.history: List[float] = []
        self.interval_s = 2.0
        self.wait_activity = ""
        self.wait_text = ""
        self._wait_starting = False   # a wait_stable call is out (see `waiting`)
        self._abort_requested = False   # Abort pressed while that call was out: sent once its id arrives
        self.changed = Event()
        self._poll: Optional[Handle] = None
        self._poll_failed = False

    # ---- live reading -----------------------------------------------------------------------------------

    def start_polling(self, interval_s: Optional[float] = None) -> None:
        """Reads now and then every interval_s (the last interval when None) until stop_polling()."""
        if interval_s is not None:
            self.interval_s = interval_s
        self.stop_polling()
        self.read()
        self._poll = self._scheduler.every(int(self.interval_s * 1000), self._poll_once)

    def _poll_once(self) -> None:
        self.read()

    def stop_polling(self) -> None:
        if self._poll is not None:
            self._poll.cancel()
            self._poll = None

    @property
    def polling(self) -> bool:
        return self._poll is not None

    def read(self) -> Call[ChamberReading]:
        """Reads the chamber; without one to read, resolves with the last reading (None before the first)."""
        if not self.can("instruments.chamber.read"):
            # Call is invariant, so Optional here would ripple into every caller of read()
            return Call.succeeded(self.reading)  # type: ignore[arg-type]

        def done(reading: ChamberReading) -> None:
            self._poll_failed = False
            self.reading = reading
            self.history = (self.history + [reading.actual_c])[-HISTORY:]
            self.changed.emit()

        def failed(error: ApiError) -> None:
            if not self._poll_failed:  # one log line per outage, not one per poll
                self._log.warning(f"Couldn't read the chamber ({error.message})")
            self._poll_failed = True

        return self._gateway.chamber_read(self.instrument_id).then(done, failed)

    # ---- setpoint and waiting ------------------------------------------------------------------------------

    def set_temperature(self, celsius: float) -> Call[None]:
        def done(_: None) -> None:
            self._log.success(f"Chamber setpoint {celsius:g} °C")
            self.read()

        return self._gateway.chamber_set_temp(self.instrument_id, celsius).then(
            done, lambda e: self._errors.present(e, "Set temperature"))

    @property
    def waiting(self) -> bool:
        """A wait is running, or its start call is still out: so a double-click can't start a second wait before
        the first one's reply (and its activity id) arrives."""
        return bool(self.wait_activity) or self._wait_starting

    def wait_stable(self, tolerance_c: float, hold_s: float) -> Call[str]:
        """Starts waiting until the reading stays within tolerance for hold_s (an abortable activity). Refused
        (BUSY) while a wait is starting or running."""
        if self.waiting:
            return Call.failed(ApiError(ErrorCode.BUSY, "Already waiting for the chamber to settle"))

        def started(activity_id: str) -> None:
            self._wait_starting = False
            self.wait_activity = activity_id
            self.wait_text = "Waiting for the chamber to settle"
            self._bench.follow(activity_id, instrument_id, self._progress, self._finished)
            if self._abort_requested and self.wait_activity:   # still running (it may have finished already)
                self._bench.abort(activity_id)
            self._abort_requested = False
            self.changed.emit()

        def failed(error: ApiError) -> None:
            self._wait_starting = False
            self._abort_requested = False
            self.changed.emit()
            self._errors.present(error, "Wait for stable")

        instrument_id = self.instrument_id
        self._wait_starting = True
        self.changed.emit()
        return self._gateway.chamber_wait_stable(instrument_id, tolerance_c, hold_s).then(started, failed)

    def abort_wait(self) -> None:
        """Stops the wait. Pressed before the station has given it an id (the Stop button shows from the click),
        the abort is remembered and sent as soon as it does; it was dropped before."""
        if self.wait_activity:
            self._bench.abort(self.wait_activity)
        elif self._wait_starting:
            self._abort_requested = True

    def _progress(self, event: ActivityProgress) -> None:
        self.wait_text = event.message
        self.changed.emit()

    def _finished(self, event: ActivityFinished) -> None:
        self.wait_activity = ""
        if event.ok:
            self.wait_text = "Stable"
        else:
            self.wait_text = "Stopped" if event.error is None else event.error.message
            if event.error is not None:
                self._errors.present(event.error, "Wait for stable")
        self.read()
        self.changed.emit()
