"""Register dump files (req 12) on disk: `<name>_<stamp>.csv` in the dumps folder, in core/dumps.py's format."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from sibench_ui.core.dumps import parse_csv, to_csv
from sibench_ui.models.dumps import RegisterDump


def write_csv(directory: Path, dump: RegisterDump) -> Path:
    """Writes the dump as `<name>_<stamp>.csv` in `directory` (created if needed) and returns the path."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / dump.file_name
    path.write_text(to_csv(dump), encoding="utf-8")
    return path


def read_csv(path: Path) -> RegisterDump:
    """Reads a dump CSV. The name and time come from the file name, or the file's mtime when it has none.

    Raises:
        ValueError: The file isn't a register dump, or a row isn't Peripheral,Register,Address,Value.
        OSError: The file can't be read.
    """
    path = Path(path)
    modified = dt.datetime.fromtimestamp(path.stat().st_mtime)
    return parse_csv(path.read_text(encoding="utf-8-sig"), path.name, modified)
