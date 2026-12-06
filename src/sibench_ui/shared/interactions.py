"""InteractionService: how services ask the user something without knowing QML exists.

DialogsViewModel implements it for the real UI; ScriptedInteractions answers in tests.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List, Optional, Protocol, Tuple

from sibench_ui.gateway.call import Call
from sibench_ui.models.dialogs import Alert, ConfirmAnswer, ConfirmRequest, PromptRequest


class InteractionService(Protocol):
    def confirm(self, request: ConfirmRequest) -> Call: ...       # -> ConfirmAnswer
    def prompt(self, request: PromptRequest) -> Call: ...         # -> dict | None (cancelled)
    def alert(self, alert: Alert) -> None: ...
    def toast(self, level: str, text: str) -> None: ...
    def choose_save_file(self, title: str, suggested: str, filters: str) -> Call: ...  # -> path str | None
    def choose_open_file(self, title: str, filters: str,
                         start_dir: Optional[Path] = None) -> Call: ...  # -> path str | None; opens in the home folder
    def show_code(self, title: str, code: str) -> None: ...       # req 16 code dialog


def save_file(interactions: InteractionService, title: str, suggested: str, filters: str,
              write: Callable[[Path], Any], done: Callable[[str], str]) -> Call:
    """Asks for a file name, writes the file there with `write(path)`, and toasts how it went.

    Args:
        interactions: Where to ask and toast.
        title: The save dialog's title.
        suggested: The suggested file name or path.
        filters: The dialog's file type filter, e.g. "CSV files (*.csv)".
        write: Writes the file (called only once a path was chosen); an OSError becomes an error toast.
        done: The success toast for the chosen path.

    Returns:
        The file dialog's call (resolved with the path, or None when cancelled).
    """
    def chosen(path: Optional[str]) -> None:
        if not path:
            return
        try:
            write(Path(path))
        except OSError as exc:
            interactions.toast("error", f"Couldn't save {Path(path).name}: {exc.strerror or exc}")
            return
        interactions.toast("success", done(path))

    return interactions.choose_save_file(title, suggested, filters).then(chosen)


def save_text(interactions: InteractionService, title: str, suggested: str, filters: str,
              text: Callable[[], str], done: Callable[[str], str], encoding: str = "utf-8") -> Call:
    """save_file for text: `text()` builds it once a path was chosen. encoding "utf-8-sig" adds the BOM Excel
    wants for non-ASCII."""
    return save_file(interactions, title, suggested, filters,
                     lambda path: path.write_text(text(), encoding=encoding), done)


class ScriptedInteractions:
    """Test double: queue answers with answer_next(); every request is recorded."""

    def __init__(self) -> None:
        self.confirms: List[ConfirmRequest] = []
        self.prompts: List[PromptRequest] = []
        self.alerts: List[Alert] = []
        self.toasts: List[Tuple[str, str]] = []
        self.codes: List[Tuple[str, str]] = []
        self.save_requests: List[Tuple[str, str]] = []
        self.open_requests: List[Tuple[str, Optional[Path]]] = []
        self._answers: Deque[Any] = deque()
        self._save_paths: Deque[Optional[str]] = deque()
        self._open_paths: Deque[Optional[str]] = deque()

    def answer_next(self, answer: Any) -> None:
        """Queues an answer: a bool or ConfirmAnswer for the next confirm, anything else (a dict of values, or
        None to cancel) for the next prompt. Each kind is answered in order; with nothing of its kind queued, a
        confirm is declined and a prompt cancelled. Keeping the kinds apart means an answer whose dialog never
        opened (the request failed first) can't answer a different kind of dialog later."""
        self._answers.append(answer)

    def take_answer(self, confirm: bool) -> Any:
        """The next queued answer for a confirm (a ConfirmAnswer) or a prompt (dict or None), or the default.
        Also lets a test pass its scripted answers to the real QML dialogs."""
        for answer in self._answers:
            if isinstance(answer, (bool, ConfirmAnswer)) == confirm:
                self._answers.remove(answer)
                return ConfirmAnswer(answer) if isinstance(answer, bool) else answer
        return ConfirmAnswer(False) if confirm else None

    def confirm(self, request: ConfirmRequest) -> Call:
        self.confirms.append(request)
        return Call.succeeded(self.take_answer(confirm=True))

    def prompt(self, request: PromptRequest) -> Call:
        self.prompts.append(request)
        answer: Optional[Dict[str, str]] = self.take_answer(confirm=False)
        return Call.succeeded(answer)

    def alert(self, alert: Alert) -> None:
        self.alerts.append(alert)

    def toast(self, level: str, text: str) -> None:
        self.toasts.append((level, text))

    def answer_save(self, path: Optional[str]) -> None:
        self._save_paths.append(path)

    def choose_save_file(self, title: str, suggested: str, filters: str) -> Call:
        self.save_requests.append((title, suggested))
        return Call.succeeded(self._save_paths.popleft() if self._save_paths else None)

    def show_code(self, title: str, code: str) -> None:
        self.codes.append((title, code))

    def answer_open(self, path: Optional[str]) -> None:
        self._open_paths.append(path)

    def choose_open_file(self, title: str, filters: str, start_dir: Optional[Path] = None) -> Call:
        self.open_requests.append((title, start_dir))
        return Call.succeeded(self._open_paths.popleft() if self._open_paths else None)
