"""The harness's files in ~/.debug_harness: preferences, the configuration draft, named profiles, and the user's
sequences (framework sequence files, read and written only through the test_sequence library: H-SEQ-1).

Writes are atomic (a temporary file, then a rename), so a crash never leaves half a file (H-CFG-4). Every file
carries a schema version: an older one is migrated when it's read, and a newer or unknown one is refused with a
message rather than guessed at.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from test_sequence import ArrayOfTestSequence, SequenceFileError, read_sequence, write_sequence

SCHEMA_VERSION = 1
# A profile name is a file name: letters, digits, spaces, dots, dashes and underscores, starting and ending with a
# letter or digit (no ".", "..", or trailing dot or space, which Windows drops), and none of Windows' device names.
_NAME = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9 _.-]{0,62}[A-Za-z0-9])?$")
_DEVICES = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
NAME_RULE = ("Use letters, digits, spaces, dots, dashes and underscores (up to 64), "
             "starting and ending with a letter or digit")


def _no_constants(name: str) -> float:
    raise ValueError(f"{name} isn't a number JSON allows")


class StoreError(Exception):
    """A file that can't be used: unreadable, or written by a newer version."""


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"schema": SCHEMA_VERSION, **data}, indent=2, allow_nan=False)
    # Unique per writer: two harness windows saving at once don't share a temporary file
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def read_json(path: Path) -> Optional[Dict[str, Any]]:
    """The file's data without its schema field; None when there's no file."""
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=_no_constants)
    except (OSError, ValueError) as exc:
        raise StoreError(f"{path.name} can't be read: {exc}") from exc
    if not isinstance(data, dict):
        raise StoreError(f"{path.name} isn't a settings file")
    version = data.pop("schema", None)
    if isinstance(version, bool) or version != SCHEMA_VERSION:
        raise StoreError(f"{path.name} has schema version {version!r}; this version reads {SCHEMA_VERSION}")
    return data


class HarnessFiles:
    def __init__(self, home: Path) -> None:
        self.home = home

    @property
    def _profiles(self) -> Path:
        return self.home / "profiles"

    # preferences: theme and text size
    def load_preferences(self) -> Dict[str, Any]:
        try:
            return read_json(self.home / "preferences.json") or {}
        except StoreError:
            return {}    # preferences are cosmetic: start from the defaults

    def save_preferences(self, prefs: Dict[str, Any]) -> None:
        write_json(self.home / "preferences.json", prefs)

    # the configuration draft, saved as the user edits (H-CFG-3), valid or not, with the last instance looked at
    # (H-CFG-6)
    def load_draft(self) -> Optional[Dict[str, Any]]:
        data = read_json(self.home / "draft.json")
        return data.get("draft") if data else None

    def load_last_instance(self) -> str:
        try:
            return _instance(read_json(self.home / "draft.json"))
        except StoreError:
            return ""

    def save_draft(self, draft: Dict[str, Any], instance: str = "") -> None:
        write_json(self.home / "draft.json", {"draft": draft, "selection": {"instance": instance}})

    # named profiles (H-CFG-4)
    def profile_names(self) -> List[str]:
        try:
            return sorted(p.stem for p in self._profiles.glob("*.json") if p.is_file() and valid_name(p.stem))
        except OSError:
            return []

    def save_profile(self, name: str, draft: Dict[str, Any], instance: str = "") -> None:
        """A profile remembers the last instance with the configuration (H-CFG-4)."""
        write_json(self._profile_path(name), {"draft": draft, "selection": {"instance": instance}})

    def load_profile(self, name: str) -> Tuple[Dict[str, Any], str]:
        """The profile's draft and its last instance ("" when it has none)."""
        data = read_json(self._profile_path(name))
        if data is None or not isinstance(data.get("draft"), dict):
            raise StoreError(f"No profile named {name}")
        return data["draft"], _instance(data)

    def _profile_path(self, name: str) -> Path:
        """The profile's file, always directly in the profiles folder: a name is never a path."""
        if not valid_name(name):
            raise StoreError(NAME_RULE)
        return self._profiles / f"{name}.json"


    # sequences (H-SEQ-2): <name>.xml in the sequences folder
    @property
    def sequences_folder(self) -> Path:
        return self.home / "sequences"

    def sequence_names(self) -> List[str]:
        try:
            return sorted((p.stem for p in self.sequences_folder.glob("*.xml") if p.is_file() and valid_name(p.stem)),
                          key=str.lower)
        except OSError:
            return []

    def load_sequence(self, name: str) -> ArrayOfTestSequence:
        path = self.sequence_path(name)
        try:
            return read_sequence(path)
        except SequenceFileError as exc:
            first = exc.issues[0] if exc.issues else None
            where = f" (line {first.line})" if first is not None and first.line else ""
            raise StoreError(f"{name} isn't a sequence file the library accepts{where}: "
                             f"{first.message if first else 'unknown problem'}") from exc
        except OSError as exc:
            raise StoreError(f"{name} can't be read: {exc.strerror or exc}") from exc

    def save_sequence(self, name: str, model: ArrayOfTestSequence) -> None:
        """Raises SequenceFileError if the schema wouldn't accept it, OSError if it can't be written."""
        path = self.sequence_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        write_sequence(model, path)

    def sequence_stamp(self, name: str) -> str:
        """The SHA-256 of the sequence's file as it is on disk now, "" when there's none: whether another program
        (the Sequence Editor, say) changed it since the harness read or wrote it."""
        try:
            return hashlib.sha256(self.sequence_path(name).read_bytes()).hexdigest()
        except (OSError, StoreError):
            return ""

    def delete_sequence(self, name: str) -> None:
        self.sequence_path(name).unlink(missing_ok=True)

    def sequence_path(self, name: str) -> Path:
        """Always directly in the sequences folder: a name is never a path."""
        if not valid_name(name):
            raise StoreError(NAME_RULE)
        return self.sequences_folder / f"{name}.xml"


def _instance(data: Optional[Dict[str, Any]]) -> str:
    """The remembered instance in a draft or profile file; "" if there's none or it isn't text (a hand edit)."""
    selection = data.get("selection") if data else None
    instance = selection.get("instance") if isinstance(selection, dict) else None
    return instance if isinstance(instance, str) else ""


def valid_name(name: str) -> bool:
    return _NAME.fullmatch(name) is not None and name.split(".")[0].strip().upper() not in _DEVICES
