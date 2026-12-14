"""The system's file and folder dialogs, for any tool's ViewModels. Each is modal and returns None when cancelled.

They need the QApplication every tool creates, so QFileDialog is imported only when one opens: tests swap these
for a function that answers at once.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

SaveChooser = Callable[[str, str, str], Optional[str]]          # (title, suggested name or path, filters)
FolderChooser = Callable[[str, str], Optional[str]]             # (title, folder to start in)


def choose_save_file(title: str, suggested: str, filters: str) -> Optional[str]:
    """Where to save. `suggested` is a file name, put in the home folder, or a full path."""
    from PyQt5.QtWidgets import QFileDialog
    path, _ = QFileDialog.getSaveFileName(None, title, str(Path.home() / suggested), filters)
    return path or None


def choose_open_file(title: str, filters: str, start_dir: Optional[Path] = None) -> Optional[str]:
    """A file to open, starting in `start_dir` when it exists, else the home folder."""
    from PyQt5.QtWidgets import QFileDialog
    folder = start_dir if start_dir is not None and start_dir.is_dir() else Path.home()
    path, _ = QFileDialog.getOpenFileName(None, title, str(folder), filters)
    return path or None


def choose_folder(title: str, start: str = "") -> Optional[str]:
    """A folder, starting in `start` when it exists, else the home folder."""
    from PyQt5.QtWidgets import QFileDialog
    folder = start if start and Path(start).is_dir() else str(Path.home())
    path = QFileDialog.getExistingDirectory(None, title, folder)
    return str(Path(path)) if path else None
