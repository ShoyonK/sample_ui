"""ShellViewModel: the window around the pages (H-UI-2..5). Exposed to QML as `app`; the page ViewModels are its
constant children (app.setup, app.tests, app.sequences, app.run, app.diagnostics, app.settings, app.console), and
so is StartupViewModel, the question at startup (app.startup, H-RUN-14).

It holds the navigation, the theme and text size, the state pill, the top bar's buttons (the session, Recover,
Disconnect DUT, Open in SiBench) with the reason each is disabled, the confirmations, and the status bar.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional, Sequence

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from bench_kit.qt.shims import pyqtProperty
from bench_kit.qt.viewmodel import BaseViewModel, copy_to_clipboard, qprop
from bench_kit.zoom import DEFAULT_FONT_SCALE, MAX_FONT_SCALE, MIN_FONT_SCALE, step_font_scale, zoom_percent
from debug_harness.core import states
from debug_harness.domains.setup.service import ConfigService
from debug_harness.domains.shell.bench import BenchService
from debug_harness.domains.shell.session import SessionService
from debug_harness.domains.shell.situation import situation
from debug_harness.domains.shell.startup import ASKING, WAITING, StartupService
from debug_harness.models.config import POSITIONS
from debug_harness.state.preferences import PreferencesState
from debug_harness.state.station import StationState
from debug_harness.state.status import StatusLine

# key, label, icon (Icon.qml glyph names), page form
PAGES: List[Dict[str, str]] = [
    {"key": "setup", "label": "Setup", "icon": "settings"},
    {"key": "tests", "label": "Tests", "icon": "flask"},
    {"key": "sequences", "label": "Sequences", "icon": "list"},
    {"key": "run", "label": "Run", "icon": "play"},
    {"key": "diagnostics", "label": "Diagnostics", "icon": "pulse"},
    {"key": "settings", "label": "Settings", "icon": "tools"},
]


CONFIRMS = {
    # H-RUN-11: recovery after a fault, once the user knows the bench state is unknown
    "recover": ("Recover position {position} on {station}?",
                "After a fault the bench state is unknown: rails may still be powered and the {dut} DUT connected. "
                "Recovery clears the fault so a new session can open; it doesn't rerun anything and doesn't make "
                "the hardware safe.",
                "Recover"),
    # H-RUN-13: the window never closes leaving a session silently open
    "quit": ("Close the session before quitting?",
             "A session is open on {station}, position {position} ({dut}). Quitting now would leave it open, "
             "with the DUT as the "
             "session left it. Close it first (a running test is cancelled), or keep the window open.",
             "Close session and quit"),
    # H-XML-4: edits are never dropped silently
    "edits": ("Quit without saving your edits?",
              "{edits} {have} edits that aren't saved. Quitting now loses them. Keep the window open to run or "
              "revert them.",
              "Quit without saving"),
    # H-EXT-2: an explicit disconnect, never instead of cleanup
    "disconnect": ("Disconnect the DUT on {station}, position {position}?",
                   "This closes the connection to the {dut} DUT. A test running now may fail. Nothing is powered "
                   "down, and it isn't a substitute for closing the session, which cleans up. Your user name, the "
                   "time and the reason are written to the log.",
                   "Disconnect"),
}


class ShellViewModel(BaseViewModel):
    changed = pyqtSignal()
    quitReady = pyqtSignal()        # the session is closed: the window may close now

    def __init__(self, state: StationState, prefs: PreferencesState, status: StatusLine, config: ConfigService,
                 sessions: SessionService, bench: BenchService, children: Dict[str, QObject],
                 unsaved: Callable[[], Sequence[str]] = lambda: (), parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._state = state
        self._prefs = prefs
        self._status = status
        self._config = config
        self._sessions = sessions
        self._actions = bench
        self._unsaved = unsaved          # the instances with unsaved edits
        self._edits_dropped = False      # the user chose to quit without saving them
        self._children = children
        for child in children.values():
            child.setParent(self)
        self._page = "setup"
        self._dark_mode = False
        self._font_scale = DEFAULT_FONT_SCALE
        self._zoom_text = "100%"
        self._can_zoom_in = self._can_zoom_out = True
        self._state_text = states.DISCONNECTED
        self._state_level = "warn"
        self._station_text = ""
        self._bench_text = ""
        self._status_message = ""
        self._session_open = False
        self._can_open = self._can_close = self._can_recover = False
        self._open_why = self._close_why = self._recover_why = ""
        self._show_recover = False
        self._show_disconnect = self._can_disconnect = self._can_open_sibench = False
        self._disconnect_why = self._open_sibench_why = ""
        self._confirm_kind = ""         # the open confirmation: "recover", "quit" or ""
        self._confirm_title = self._confirm_text = self._confirm_button = self._confirm_error = ""
        self._confirm_busy = False
        self._confirm_reason = ""       # Disconnect DUT asks why
        # kept as they were while the dialog fades out after it's answered
        self._confirm_needs_reason = False
        self._confirm_cancel = "Cancel"
        for source in (state.changed, prefs.changed, status.changed, config.changed):
            source.connect(lambda *_: self._refresh())
        self._refresh()

    page = qprop(str, "_page", changed)
    darkMode = qprop(bool, "_dark_mode", changed)
    fontScale = qprop(float, "_font_scale", changed)
    zoomText = qprop(str, "_zoom_text", changed)
    canZoomIn = qprop(bool, "_can_zoom_in", changed)
    canZoomOut = qprop(bool, "_can_zoom_out", changed)
    stateText = qprop(str, "_state_text", changed)
    stateLevel = qprop(str, "_state_level", changed)
    stationText = qprop(str, "_station_text", changed)
    benchText = qprop(str, "_bench_text", changed)        # station · position · DUT kind (section 9.2)
    statusMessage = qprop(str, "_status_message", changed)
    sessionOpen = qprop(bool, "_session_open", changed)
    canOpenSession = qprop(bool, "_can_open", changed)
    openSessionWhy = qprop(str, "_open_why", changed)
    canCloseSession = qprop(bool, "_can_close", changed)
    closeSessionWhy = qprop(str, "_close_why", changed)
    showRecover = qprop(bool, "_show_recover", changed)
    canRecover = qprop(bool, "_can_recover", changed)
    recoverWhy = qprop(str, "_recover_why", changed)
    confirmKind = qprop(str, "_confirm_kind", changed)
    confirmTitle = qprop(str, "_confirm_title", changed)
    confirmText = qprop(str, "_confirm_text", changed)
    confirmButton = qprop(str, "_confirm_button", changed)
    confirmBusy = qprop(bool, "_confirm_busy", changed)
    confirmError = qprop(str, "_confirm_error", changed)
    confirmReason = qprop(str, "_confirm_reason", changed)
    showDisconnect = qprop(bool, "_show_disconnect", changed)
    canDisconnect = qprop(bool, "_can_disconnect", changed)
    disconnectWhy = qprop(str, "_disconnect_why", changed)
    canOpenSibench = qprop(bool, "_can_open_sibench", changed)
    openSibenchWhy = qprop(str, "_open_sibench_why", changed)

    confirmNeedsReason = qprop(bool, "_confirm_needs_reason", changed)
    confirmCancel = qprop(str, "_confirm_cancel", changed)

    @pyqtProperty("QVariantList", constant=True)
    def pages(self) -> List[Dict[str, str]]:
        return [dict(p) for p in PAGES]

    def _refresh(self) -> None:
        s = situation(self._state, self._config)
        label = states.state_label(s)
        info = self._state.info
        facts = self._state.facts
        opened, closed, recover = states.can_open_session(s), states.can_close_session(s), states.can_recover(s)
        disconnect, sibench = self._actions.can_disconnect, self._actions.can_open_sibench
        scale = self._prefs.value.font_scale
        pct = zoom_percent(scale)
        self._update(
            state_text=label, state_level=states.LEVELS[label],
            station_text=(f"{info.name} · release {info.release} · protocol {info.protocol}" if info
                          else "Not connected"),
            bench_text=" · ".join(self._bench()), status_message=self._status.text,
            session_open=bool(facts and facts.session and facts.session.state == "open"),
            can_open=opened.ok, open_why=opened.why_not, can_close=closed.ok, close_why=closed.why_not,
            show_recover=bool(facts and facts.fault) or self._state.recovering,
            can_recover=recover.ok, recover_why=recover.why_not,
            show_disconnect=bool(facts and facts.dut_connected), can_disconnect=disconnect.ok,
            disconnect_why=disconnect.why_not, can_open_sibench=sibench.ok, open_sibench_why=sibench.why_not,
            dark_mode=self._prefs.value.dark_mode, font_scale=scale, zoom_text=f"{pct}%",
            can_zoom_in=pct < zoom_percent(MAX_FONT_SCALE), can_zoom_out=pct > zoom_percent(MIN_FONT_SCALE),
        )

    @pyqtSlot(str)
    def navigate(self, key: str) -> None:
        if any(p["key"] == key for p in PAGES):
            self._update(page=key)

    @pyqtSlot()
    def openSession(self) -> None:  # noqa: N802
        self._sessions.open()     # the Run page shows once it starts (RunService.started)

    @pyqtSlot()
    def closeSession(self) -> None:  # noqa: N802
        self._sessions.close()

    @pyqtSlot()
    def recover(self) -> None:
        """Asks first (H-RUN-11); confirm() recovers."""
        self._ask("recover")

    @pyqtSlot()
    def disconnectDut(self) -> None:  # noqa: N802
        """Asks first, with a reason (H-EXT-2); confirm() disconnects."""
        self._ask("disconnect")

    @pyqtSlot(str)
    def setConfirmReason(self, text: str) -> None:  # noqa: N802
        self._update(confirm_reason=text, confirm_error="")

    @pyqtSlot()
    def openSibench(self) -> None:  # noqa: N802
        self._actions.open_sibench()

    @pyqtSlot(result="bool")
    def requestQuit(self) -> bool:  # noqa: N802
        """The window is closing: True lets it close now; False keeps it open and asks first: about edits that
        aren't saved (H-XML-4), then about an open session (H-RUN-13)."""
        if self._unsaved() and not self._edits_dropped:
            if self._confirm_kind != "edits":
                self._ask("edits")
            return False
        if not self._sessions.must_wind_down:
            return True
        if self._confirm_kind != "quit":
            self._ask("quit")
        return False

    @pyqtSlot()
    def confirm(self) -> None:
        kind = self._confirm_kind
        if kind == "recover":
            self._update(confirm_kind="")
            self._sessions.recover()
        elif kind == "disconnect":
            why = self._actions.disconnect(self._confirm_reason)
            if why:
                self._update(confirm_error=why)
            else:
                self._update(confirm_kind="", confirm_reason="")
        elif kind == "edits":
            self._edits_dropped = True
            if self.requestQuit():      # otherwise the dialog turns into the session question in place
                self._update(confirm_kind="")
                self.quitReady.emit()
        elif kind == "quit" and not self._confirm_busy:
            self._update(confirm_busy=True, confirm_error="")
            self._sessions.wind_down(self._wound_down, lambda why: self._update(confirm_busy=False,
                                                                                confirm_error=why))

    @pyqtSlot()
    def copyConfirmError(self) -> None:  # noqa: N802
        if self._confirm_error:
            copy_to_clipboard(f"{self._confirm_title}\n{self._confirm_error}")

    @pyqtSlot()
    def cancelConfirm(self) -> None:  # noqa: N802
        self._sessions.stop_winding_down()
        self._edits_dropped = False     # asked again next time: there may be other edits by then
        self._update(confirm_kind="", confirm_busy=False, confirm_error="")

    def _bench(self) -> List[str]:
        """The station, the position and the DUT kind: the open session's, otherwise Setup's."""
        info = self._state.info
        session = self._state.session_config
        kind = session.dut_kind if session is not None else str(self._config.draft.get("dut_kind", ""))
        return ([info.name] if info else []) + [f"Pos {self._state.position}", kind.upper()]

    def _ask(self, kind: str) -> None:
        """Hardware actions name the station, position and DUT they act on (section 9.3)."""
        title, text, button = CONFIRMS[kind]
        info = self._state.info
        session = self._state.session_config
        edits = list(self._unsaved())
        names = {"position": self._state.position, "station": info.name if info else "the station",
                 "dut": (session.dut_kind if session else str(self._config.draft.get("dut_kind", ""))).upper(),
                 "edits": ", ".join(edits), "have": "has" if len(edits) == 1 else "have"}
        self._update(confirm_kind=kind, confirm_title=title.format(**names), confirm_text=text.format(**names),
                     confirm_button=button, confirm_busy=False, confirm_error="", confirm_reason="",
                     confirm_needs_reason=kind == "disconnect",
                     confirm_cancel="Keep open" if kind in ("quit", "edits") else "Cancel")

    def _wound_down(self) -> None:
        self._update(confirm_kind="", confirm_busy=False)
        self.quitReady.emit()

    @pyqtSlot()
    def toggleDarkMode(self) -> None:  # noqa: N802
        self._prefs.update(dark_mode=not self._prefs.value.dark_mode)

    @pyqtSlot()
    def zoomIn(self) -> None:  # noqa: N802
        self._prefs.update(font_scale=step_font_scale(self._prefs.value.font_scale, 1))

    @pyqtSlot()
    def zoomOut(self) -> None:  # noqa: N802
        self._prefs.update(font_scale=step_font_scale(self._prefs.value.font_scale, -1))

    @pyqtSlot()
    def resetZoom(self) -> None:  # noqa: N802
        self._prefs.update(font_scale=DEFAULT_FONT_SCALE)

    def child(self, name: str) -> QObject:
        return self._children[name]

    @pyqtProperty(QObject, constant=True)
    def setup(self) -> QObject:
        return self._children["setup"]

    @pyqtProperty(QObject, constant=True)
    def tests(self) -> QObject:
        return self._children["tests"]

    @pyqtProperty(QObject, constant=True)
    def sequences(self) -> QObject:
        return self._children["sequences"]

    @pyqtProperty(QObject, constant=True)
    def diagnostics(self) -> QObject:
        return self._children["diagnostics"]

    @pyqtProperty(QObject, constant=True)
    def settings(self) -> QObject:
        return self._children["settings"]

    @pyqtProperty(QObject, constant=True)
    def run(self) -> QObject:
        return self._children["run"]

    @pyqtProperty(QObject, constant=True)
    def console(self) -> QObject:
        return self._children["console"]

    @pyqtProperty(QObject, constant=True)
    def startup(self) -> QObject:
        return self._children["startup"]


class StartupViewModel(BaseViewModel):
    """The question at startup: which position, then Connect (a session opens there) or Not now (H-RUN-14)."""
    changed = pyqtSignal()

    def __init__(self, startup: StartupService, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._startup = startup
        self._shown = self._waiting = False
        self._current_index = 0
        self._position_text = self._error = ""
        startup.changed.connect(self._refresh)
        self._refresh()

    shown = qprop(bool, "_shown", changed)
    waiting = qprop(bool, "_waiting", changed)            # Connect was pressed: waiting for the station
    currentIndex = qprop(int, "_current_index", changed)
    positionText = qprop(str, "_position_text", changed)
    error = qprop(str, "_error", changed)

    @pyqtProperty("QStringList", constant=True)
    def positions(self) -> List[str]:
        return [f"Position {p}" for p in POSITIONS]

    def _refresh(self) -> None:
        s = self._startup
        self._update(shown=s.step in (ASKING, WAITING), waiting=s.step == WAITING,
                     current_index=POSITIONS.index(s.position) if s.position in POSITIONS else 0,
                     position_text=("Waiting for the station and the DUT config…" if s.step == WAITING
                                    else s.describe(s.position)),
                     error=s.error)

    @pyqtSlot(int)
    def choose(self, index: int) -> None:
        if 0 <= index < len(POSITIONS):
            self._startup.choose(POSITIONS[index])

    @pyqtSlot()
    def connectPosition(self) -> None:  # noqa: N802
        self._startup.connect()

    @pyqtSlot()
    def notNow(self) -> None:  # noqa: N802
        self._startup.not_now()


