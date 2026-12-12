"""Shared ViewModel plumbing: a property helper, a generic dict-backed list model and a console model."""

from __future__ import annotations

import time
from typing import Any, Dict, Iterable, List, Optional

from PyQt5.QtCore import QAbstractListModel, QModelIndex, QObject, pyqtSignal, pyqtSlot
from PyQt5.QtGui import QGuiApplication

from bench_kit.qt.shims import DISPLAY_ROLE, USER_ROLE, pyqtProperty


def qprop(type_: Any, attr: str, notify: Any) -> pyqtProperty:
    """Read-only Qt property backed by `self.<attr>`. QML changes state through slots, never setters."""
    return pyqtProperty(type_, lambda self: getattr(self, attr), notify=notify)


class BaseViewModel(QObject):
    """Subclasses declare `changed = pyqtSignal()` and use `qprop(..., notify=changed)`."""

    def _update(self, **values: Any) -> None:
        """Sets backing attributes by name, `_update(foo=1)` -> `self._foo = 1`, and emits `changed` once if any
        value actually changed."""
        if self._assign(values):
            self.changed.emit()  # type: ignore[attr-defined]

    def _update_always(self, **values: Any) -> None:
        """Like _update, but emits `changed` (once) even when none of these values changed: other state behind
        `changed` moved too."""
        self._assign(values)
        self.changed.emit()  # type: ignore[attr-defined]

    def _assign(self, values: Dict[str, Any]) -> bool:
        dirty = False
        for name, value in values.items():
            attr = "_" + name
            if getattr(self, attr, _MISSING) != value:
                setattr(self, attr, value)
                dirty = True
        return dirty


_MISSING = object()


class DictListModel(QAbstractListModel):
    """A list model whose rows are dicts. Role names are the dict keys."""

    countChanged = pyqtSignal()

    def __init__(self, roles: Iterable[str], parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._roles = list(roles)
        self._role_ids = {USER_ROLE + 1 + i: name for i, name in enumerate(self._roles)}
        self._items: List[Dict[str, Any]] = []

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802 (Qt API)
        return 0 if parent.isValid() else len(self._items)

    def data(self, index: QModelIndex, role: int = DISPLAY_ROLE) -> Any:
        if not index.isValid() or not 0 <= index.row() < len(self._items):
            return None
        name = self._role_ids.get(role)
        return self._items[index.row()].get(name) if name else None

    def roleNames(self) -> Dict[int, bytes]:  # noqa: N802 (Qt API)
        return {role: name.encode() for role, name in self._role_ids.items()}

    @pyqtProperty(int, notify=countChanged)
    def count(self) -> int:
        return len(self._items)

    @pyqtSlot(int, result="QVariantMap")
    def get(self, row: int) -> Dict[str, Any]:
        return dict(self._items[row]) if 0 <= row < len(self._items) else {}

    @property
    def items(self) -> List[Dict[str, Any]]:
        return list(self._items)

    def set_items(self, items: List[Dict[str, Any]]) -> None:
        """Changes only what differs, so views keep scroll and focus: rows dropped from the front and added at the
        end (a log or console at its limit) are removed and inserted; otherwise, with the same row count, rows
        update in place; anything else resets the model."""
        items = list(items)
        dropped = self._dropped_from_front(items)
        if dropped is not None:
            kept = len(self._items) - dropped
            if dropped:
                self.beginRemoveRows(QModelIndex(), 0, dropped - 1)
                del self._items[:dropped]
                self.endRemoveRows()
            if len(items) > kept:
                self.beginInsertRows(QModelIndex(), kept, len(items) - 1)
                self._items.extend(items[kept:])
                self.endInsertRows()
            if dropped or len(items) > kept:
                self.countChanged.emit()
            return
        if len(items) == len(self._items):
            for row, item in enumerate(items):
                if item != self._items[row]:
                    self._items[row] = item
                    index = self.index(row)
                    self.dataChanged.emit(index, index)
            return
        # One row gone from, or added in, the middle (a pop-out window closed or opened): only that row changes.
        # A reset made the views rebuild every row, and every other pop-out window with it (back to its default
        # place and size, its page reloaded, an open dialog in it gone).
        changed = _one_row_apart(self._items, items)
        if changed is not None:
            if len(items) < len(self._items):
                self.beginRemoveRows(QModelIndex(), changed, changed)
                del self._items[changed]
                self.endRemoveRows()
            else:
                self.beginInsertRows(QModelIndex(), changed, changed)
                self._items.insert(changed, items[changed])
                self.endInsertRows()
            self.countChanged.emit()
            return
        self.beginResetModel()
        self._items = items
        self.endResetModel()
        self.countChanged.emit()

    def _dropped_from_front(self, items: List[Dict[str, Any]]) -> Optional[int]:
        """How many rows to drop from the front so the rest start `items`, or None when they don't.

        Only rows equal to items[0] are tried, and only a few of them (repeated rows), so a miss stays cheap.
        """
        old = self._items
        if not old:
            return 0 if items else None
        tries = 0
        for dropped in range(len(old)):
            kept = len(old) - dropped
            if kept > len(items) or old[dropped] != items[0]:
                continue
            if old[dropped:] == items[:kept]:
                return dropped
            tries += 1
            if tries == 4:
                break
        return None


def _one_row_apart(old: List[Dict[str, Any]], new: List[Dict[str, Any]]) -> Optional[int]:
    """Where the one row is that the longer list has and the shorter one lacks, or None when they differ in more
    than that."""
    short, long = (old, new) if len(old) < len(new) else (new, old)
    if len(long) - len(short) != 1:
        return None
    row = next((i for i, (a, b) in enumerate(zip(short, long)) if a != b), len(short))
    return row if short[row:] == long[row + 1:] else None


def clock_text(ts: float) -> str:
    """A timestamp as local HH:MM:SS."""
    return time.strftime("%H:%M:%S", time.localtime(ts))


def copy_to_clipboard(text: str) -> None:
    """Puts text on the clipboard; does nothing without a running Qt application (unit tests)."""
    clipboard = QGuiApplication.clipboard() if QGuiApplication.instance() is not None else None
    if clipboard is not None:
        clipboard.setText(text)


class ConsoleModel(DictListModel):
    """Run output for consoles (Actions, Sequences): time, level, text; newest at the bottom."""

    MAX_LINES = 400

    def __init__(self, parent: Optional[QObject] = None, max_lines: int = MAX_LINES) -> None:
        super().__init__(["time", "level", "text"], parent)
        self._max_lines = max_lines

    def append(self, level: str, text: str) -> None:
        line = {"time": clock_text(time.time()), "level": level, "text": text}
        self.set_items((self.items + [line])[-self._max_lines:])

    @pyqtSlot()
    def clear(self) -> None:
        self.set_items([])
