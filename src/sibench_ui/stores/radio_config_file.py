"""Reading a Radio Calculator .cfg file (req 21), in core/radio_config.py's format."""

from __future__ import annotations

from pathlib import Path

from sibench_ui.core.radio_config import parse_config
from sibench_ui.models.radio import RadioConfig


def read_radio_config(path: Path) -> RadioConfig:
    """The config in a .cfg file, named after the file.

    Raises:
        OSError, UnicodeDecodeError: The file can't be read as text.
    """
    path = Path(path)
    return parse_config(path.read_text(encoding="utf-8-sig"), path.name)
