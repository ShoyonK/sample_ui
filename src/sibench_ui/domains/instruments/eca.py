"""EcaService (req 30): trigger and channel sources, start a capture, fetch it page by page, save it as CSV.

A capture is an instrument activity; when it finishes, its result names the capture, which instruments.eca.result
returns in pages until `more` is false (the station drops it after the last page).
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from sibench_ui.core.eca import decode, to_csv
from sibench_ui.core.observable import Event
from sibench_ui.domains.instruments.bench import InstrumentBench, InstrumentService
from sibench_ui.domains.logs.service import LogService
from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError, ErrorCode
from sibench_ui.gateway.port import InstrumentsPort
from sibench_ui.models.instruments import Capture
from sibench_ui.models.station import ActivityFinished, ActivityProgress, CapturePage, CaptureSpec, EcaSources
from sibench_ui.shared.error_presenter import ErrorPresenter
from sibench_ui.state.station import StationState

PAGE = 65536


class EcaService(InstrumentService):
    """The ECA: its sources (loaded when it connects), captures, paged download and CSV export."""

    KIND = "eca"

    def __init__(self, gateway: InstrumentsPort, state: StationState, bench: InstrumentBench, errors: ErrorPresenter,
                 log: LogService) -> None:
        super().__init__(state, bench)
        self._gateway = gateway
        self._errors = errors
        self._log = log
        self.sources: Optional[EcaSources] = None
        self.capture: Optional[Capture] = None
        self.activity = ""
        self.progress_text = ""
        self.downloading = False
        # A start call is out: busy already, so a double-click can't start a second capture before the first
        # one's reply (and its activity id) arrives
        self._starting = False
        self._abort_requested = False   # Abort pressed while the capture call was out: sent once its id arrives
        self.changed = Event()
        self._watch_connection()

    @property
    def capturing(self) -> bool:
        """A capture is running, or its start call is still out."""
        return bool(self.activity) or self._starting

    @property
    def busy(self) -> bool:
        return self.capturing or self.downloading

    def _connection_changed(self, connected: bool, was_connected: bool) -> None:
        if connected and not was_connected:
            self.load_sources()
        self.changed.emit()

    def load_sources(self) -> Call[EcaSources]:
        def loaded(sources: EcaSources) -> None:
            self.sources = sources
            self.changed.emit()

        return self._gateway.eca_sources(self.instrument_id).then(
            loaded, lambda e: self._log.warning(f"Couldn't load the ECA sources ({e.message})"))

    def start(self, spec: CaptureSpec) -> Call[str]:
        """Starts a capture; when it finishes the capture is downloaded and replaces the previous one. Refused
        (BUSY) while one is starting, running or downloading."""
        if self.busy:
            return Call.failed(ApiError(ErrorCode.BUSY, "A capture is already running"))

        def started(activity_id: str) -> None:
            self._starting = False
            self.activity = activity_id
            self.progress_text = "Starting"
            self._bench.follow(activity_id, instrument_id, self._progress, self._finished)
            if self._abort_requested and self.activity:   # still running (it may have finished already)
                self._bench.abort(activity_id)
            self._abort_requested = False
            self.changed.emit()

        def failed(error: ApiError) -> None:
            self._starting = False
            self._abort_requested = False
            self.changed.emit()
            self._errors.present(error, "Start capture")

        instrument_id = self.instrument_id
        self._starting = True
        self.changed.emit()
        return self._gateway.eca_capture(instrument_id, spec).then(started, failed)

    def abort(self) -> None:
        """Stops the capture. Pressed before the station has given it an id (the Abort button shows from the
        click), the abort is remembered and sent as soon as it does; it was dropped before."""
        if self.activity:
            self._bench.abort(self.activity)
        elif self._starting:
            self._abort_requested = True

    def _progress(self, event: ActivityProgress) -> None:
        self.progress_text = f"{event.message} ({event.step}/{event.total})"
        self.changed.emit()

    def _finished(self, event: ActivityFinished) -> None:
        self.activity = ""
        capture_id = (event.result or {}).get("capture_id") if event.ok else None
        if capture_id:
            self._download(str(capture_id))
        else:
            self.progress_text = "Stopped" if event.error is None else event.error.message
            if event.error is not None:
                self._errors.present(event.error, "ECA capture")
        self.changed.emit()

    def _download(self, capture_id: str) -> None:
        """Pages until `more` is false, then the whole capture replaces the previous one."""
        self.downloading = True
        self.progress_text = "Downloading"
        channels: Dict[str, List[int]] = {}

        def page_arrived(page: CapturePage) -> None:
            try:
                for name, data in page.channels.items():
                    channels.setdefault(name, []).extend(decode(data))
            except ValueError as exc:   # not base64 (binascii.Error is a ValueError), or an odd byte count
                # raised out of here, it left `downloading` set: the card stayed busy until restart
                failed(ApiError(ErrorCode.INTERNAL, f"The station sent capture data that can't be read ({exc})"))
                return
            if page.more:
                self.progress_text = f"Downloading ({page.offset + page.count:,} of {page.meta.sample_count:,})"
                self.changed.emit()
                fetch(page.offset + page.count)
                return
            self.downloading = False
            self.capture = Capture(page.meta, channels)
            self.progress_text = f"{page.meta.sample_count:,} samples on {len(channels)} channels"
            self._log.success(f"ECA capture downloaded ({self.progress_text})")
            self.changed.emit()

        def failed(error: ApiError) -> None:
            self.downloading = False
            self.progress_text = error.message
            self._errors.present(error, "Download capture")
            self.changed.emit()

        def fetch(offset: int) -> None:
            self._gateway.eca_result(capture_id, offset, PAGE).then(page_arrived, failed)

        fetch(0)

    def save_csv(self, path: Path) -> None:
        """Writes the current capture as CSV. Raises OSError when the file can't be written."""
        if self.capture is None:
            return
        Path(path).write_text(to_csv(self.capture), encoding="utf-8")
        self._log.success(f"Saved the ECA capture to {path}")
