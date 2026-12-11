"""UI breadcrumbs for the station trace: what the user did, recorded next to the calls it caused.

ServiceContainer leaves them when it's given a `breadcrumb(event, **fields)` (TraceRecorder.record_ui): a page
opened (`navigate`), a DUT chosen (`set_position`), a window opened or closed (`window_open`, `window_close`), a
confirmation answered (`confirm_answer`) and a prompt submitted or cancelled (`prompt_submit`). The replay station
skips them; sibench-trace (station_client/trace_inspect.py) shows them in the timeline.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, List, Optional

from typing_extensions import Callable, Protocol

from sibench_ui.gateway.call import Call
from sibench_ui.models.dialogs import Alert, ConfirmAnswer, ConfirmRequest, PromptRequest
from sibench_ui.shared.interactions import InteractionService



class Breadcrumb(Protocol):
    """Where breadcrumbs go: TraceRecorder.record_ui."""

    def __call__(self, event: str, **fields: Any) -> None: ...


class BreadcrumbInteractions:
    """An InteractionService that records how each confirmation and prompt was answered, then passes it on."""

    def __init__(self, inner: InteractionService, breadcrumb: Breadcrumb) -> None:
        self.inner = inner
        self._breadcrumb = breadcrumb

    def confirm(self, request: ConfirmRequest) -> Call:
        def answered(answer: Any) -> None:
            accepted = answer.accepted if isinstance(answer, ConfirmAnswer) else bool(answer)
            self._breadcrumb("confirm_answer", title=request.title, accepted=accepted)
        return self.inner.confirm(request).then(answered)

    def prompt(self, request: PromptRequest) -> Call:
        def answered(values: Any) -> None:
            if values is None:
                self._breadcrumb("prompt_submit", title=request.title, cancelled=True)
            else:
                self._breadcrumb("prompt_submit", title=request.title, values=values)
        return self.inner.prompt(request).then(answered)

    # the rest as they are

    def alert(self, alert: Alert) -> None:
        self.inner.alert(alert)

    def toast(self, level: str, text: str) -> None:
        self.inner.toast(level, text)

    def choose_save_file(self, title: str, suggested: str, filters: str) -> Call:
        return self.inner.choose_save_file(title, suggested, filters)

    def choose_open_file(self, title: str, filters: str, start_dir: Optional[Path] = None) -> Call:
        return self.inner.choose_open_file(title, filters, start_dir)

    def show_code(self, title: str, code: str) -> None:
        self.inner.show_code(title, code)


class _Signal(Protocol):
    def connect(self, slot: Callable[..., Any], /) -> Any: ...


class _Shell(Protocol):
    @property
    def currentPage(self) -> str: ...  # noqa: N802 (the QML property)
    @property
    def changed(self) -> _Signal: ...


class _Windows(Protocol):
    @property
    def changed(self) -> _Signal: ...
    def open_keys(self) -> List[str]: ...


class _State(Protocol):
    @property
    def position_changed(self) -> _Signal: ...


def follow_shell(shell: _Shell, windows: _Windows, state: _State, breadcrumb: Breadcrumb) -> None:
    """Records page changes, window opens and closes, and DUT switches."""
    page = shell.currentPage
    open_keys = set(windows.open_keys())

    def page_changed(*_: Any) -> None:
        nonlocal page
        if shell.currentPage != page:
            page = shell.currentPage
            breadcrumb("navigate", page=page)

    def windows_changed(*_: Any) -> None:
        nonlocal open_keys
        now = set(windows.open_keys())
        for key in sorted(now - open_keys):
            breadcrumb("window_open", key=key)
        for key in sorted(open_keys - now):
            breadcrumb("window_close", key=key)
        open_keys = now

    shell.changed.connect(page_changed)
    windows.changed.connect(windows_changed)
    state.position_changed.connect(lambda position: breadcrumb("set_position", position=position))
