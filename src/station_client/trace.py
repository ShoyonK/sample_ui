"""The wire flight recorder: every request, reply, event and connection change, written to a JSON Lines trace.

A Connection (or a Link, for every connection it opens) given a `tracer` reports to it what crosses the wire:
`on_tx` for each request just before it's sent, `on_rx` for each message the owner dispatches (`on_rx_invalid` for
one that isn't JSON), and `on_link` when a connection opens or ends. TraceRecorder writes those as one JSON object
per line, flushed as it goes, so a crash loses at most the line being written. An application can add its own
breadcrumbs (`record_ui`): what the user did, next to the calls it caused.

A trace looks like this (station_client/trace_inspect.py reads it; the SiBench replay station plays it back):

    {"v": 1, "kind": "header", "started_wall": "2026-12-10T20:42:00", "client": "sibench-gui", ...}
    {"t_ms": 4, "conn": 1, "dir": "link", "event": "opened"}
    {"t_ms": 6, "conn": 1, "dir": "tx", "msg": {"jsonrpc": "2.0", "id": 1, "method": "sys.hello", ...}}
    {"t_ms": 9, "conn": 1, "dir": "rx", "msg": {"jsonrpc": "2.0", "id": 1, "result": {...}}}
    {"t_ms": 512, "conn": 1, "dir": "ui", "event": "set_position", "position": 2}
    {"t_ms": 8420, "conn": 1, "dir": "link", "event": "closed", "reason": "Lost the connection to the station"}

- `t_ms` counts from the start of the trace on the monotonic clock, so a change of the wall clock can't reorder it.
- `conn` numbers the connections: it goes up on every `opened`, so a drop and the reconnect after it are visible.
  A `closed` the client chose (it closed the link) says `"deliberate": true`; any other is the connection lost.
- What the recorder says about a frame sits beside `msg`, never in it: a frame kept only as a summary has
  `"truncated_bytes": n` (and `msg` keeps just its jsonrpc, id and method); one that wasn't JSON has
  `"not_json": "<its start>"` and no `msg`.
- A flight recorder (TraceRecorder.flight_recorder) keeps its traces small: a frame over `max_frame_bytes` is
  kept as a summary, and a file over `max_file_bytes` is moved to `<name>.1` and started again (the new file's
  header says `"rotated": true`; it starts partway through a connection). Old traces are deleted after
  `RETENTION_DAYS`. A recorder made with neither limit keeps everything (a lossless capture).
- Writing never fails the caller: the first OSError (a full disk, a locked file) is logged and recording stops.

The owner's thread reports wire traffic; an application may record breadcrumbs from another. A lock keeps lines
whole and in order either way. read_trace() reads a trace back as TraceRecords.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import math
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from types import TracebackType
from typing import IO, Any, Callable, Dict, Iterable, Iterator, List, Optional, Type

import orjson
from typing_extensions import Protocol

TRACE_VERSION = 1
FLIGHT_MAX_FRAME_BYTES = 256 * 1024
FLIGHT_MAX_FILE_BYTES = 25 * 1024 * 1024
RETENTION_DAYS = 30
TRACE_GLOB = "trace_*.jsonl*"
NOT_JSON_KEPT = 512   # how much of a frame that isn't JSON is kept

# record directions, and link events
TX, RX, LINK, UI = "tx", "rx", "link", "ui"
OPENED, CLOSED = "opened", "closed"

_log = logging.getLogger(__name__)


def dumps(value: Any, sort_keys: bool = False) -> bytes:
    """One value as compact UTF-8 JSON (orjson). What JSON has no form for is written as its repr(). orjson
    refuses an integer past 64 bits: such a value is written by the standard library instead. One that can't be
    written at all (it contains itself) becomes a note saying so, so a line is never lost."""
    option = orjson.OPT_NON_STR_KEYS | (orjson.OPT_SORT_KEYS if sort_keys else 0)
    try:
        return orjson.dumps(value, default=repr, option=option)
    except orjson.JSONEncodeError:
        try:
            return json.dumps(_plain(value), separators=(",", ":"), ensure_ascii=False, allow_nan=False,
                              sort_keys=sort_keys, default=repr).encode("utf-8")
        except (ValueError, TypeError, RecursionError) as exc:
            return orjson.dumps({"_unwritable": str(exc)})


def _plain(value: Any, depth: int = 0) -> Any:
    """What the standard library writes the way orjson would: NaN and infinities as null, keys as strings."""
    if depth > 200:
        raise ValueError("Circular reference detected")
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k if isinstance(k, str) else str(k): _plain(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v, depth + 1) for v in value]
    return value


def loads(line: bytes) -> Any:
    """One JSON value (orjson). Raises ValueError when it isn't JSON."""
    return orjson.loads(line)


class WireTracer(Protocol):
    """What a Connection reports to. TraceRecorder is one; a test can pass its own."""

    def on_link(self, event: str, reason: str = "", deliberate: bool = False) -> None: ...
    def on_tx(self, message: Dict[str, Any]) -> None: ...
    def on_rx(self, message: Any) -> None: ...
    def on_rx_invalid(self, body: bytes) -> None: ...
    def close(self) -> None: ...


class TraceRecorder:
    """See the module docstring. `header` adds fields to the header line (client, host, port...). Usable as a
    context manager, which closes it."""

    def __init__(self, path: Path, max_frame_bytes: Optional[int] = None, max_file_bytes: Optional[int] = None,
                 clock: Callable[[], float] = time.monotonic, **header: Any) -> None:
        self.path = Path(path)
        self.max_frame_bytes = max_frame_bytes
        self.max_file_bytes = max_file_bytes
        self._clock = clock
        self._start = clock()
        self._header = {"v": TRACE_VERSION, "kind": "header",
                        "started_wall": dt.datetime.now().isoformat(timespec="seconds"), **header}
        self._lock = threading.Lock()
        self._file: Optional[IO[bytes]] = None
        self._bytes = 0
        self._conn = 0
        self._last_t = 0
        self.failed = False   # an OSError stopped the recording
        self.closed = False
        with self._lock:
            self._open_file(rotated=False)

    @classmethod
    def flight_recorder(cls, folder: Path, now: Optional[dt.datetime] = None, **header: Any) -> "TraceRecorder":
        """An always-on recorder: a new trace_<YYYYMMDD_HHMMSS>_<pid>.jsonl in `folder`, frames and file size
        capped. The process id keeps two tools started in the same second from writing one file. Traces older than
        RETENTION_DAYS are deleted first."""
        now = now or dt.datetime.now()
        prune_traces(folder, RETENTION_DAYS, now)
        path = Path(folder) / f"trace_{now:%Y%m%d_%H%M%S}_{os.getpid()}.jsonl"
        return cls(path, FLIGHT_MAX_FRAME_BYTES, FLIGHT_MAX_FILE_BYTES, **header)

    def __enter__(self) -> "TraceRecorder":
        return self

    def __exit__(self, exc_type: Optional[Type[BaseException]], exc: Optional[BaseException],
                 tb: Optional[TracebackType]) -> None:
        self.close()

    # ---- what a connection reports ---------------------------------------------------------------------------

    def on_link(self, event: str, reason: str = "", deliberate: bool = False) -> None:
        extra: Dict[str, Any] = {"event": event}
        if reason:
            extra["reason"] = reason
        if deliberate:
            extra["deliberate"] = True
        self._record(LINK, extra, opens=event == OPENED)

    def on_tx(self, message: Dict[str, Any]) -> None:
        self._record(TX, {"msg": message})

    def on_rx(self, message: Any) -> None:
        self._record(RX, {"msg": message})

    def on_rx_invalid(self, body: bytes) -> None:
        """A frame that isn't JSON: its start is kept."""
        self._record(RX, {"not_json": body[:NOT_JSON_KEPT].decode("utf-8", "replace")})

    def record_ui(self, event: str, **fields: Any) -> None:
        """A breadcrumb of the application's: what the user did (a page opened, a DUT chosen, a dialog answered)."""
        self._record(UI, {"event": event, **fields})

    def close(self) -> None:
        with self._lock:
            self.closed = True
            self._close_file()

    # ---- writing ---------------------------------------------------------------------------------------------

    def _record(self, direction: str, extra: Dict[str, Any], opens: bool = False) -> None:
        with self._lock:
            if self._file is None:
                return
            if opens:
                self._conn += 1
            # never backwards, so the order of the lines is the order of the times
            self._last_t = max(self._last_t, int((self._clock() - self._start) * 1000))
            record = {"t_ms": self._last_t, "conn": self._conn, "dir": direction, **extra}
            self._write(self._line(record))

    def _line(self, record: Dict[str, Any]) -> bytes:
        line = dumps(record)
        msg = record.get("msg")
        if self.max_frame_bytes is not None and isinstance(msg, dict) and len(line) > self.max_frame_bytes:
            summary = {k: msg[k] for k in ("jsonrpc", "id", "method") if k in msg}
            line = dumps({**record, "truncated_bytes": len(dumps(msg)), "msg": summary})
        return line + b"\n"

    def _write(self, line: bytes) -> None:
        assert self._file is not None
        size = len(line)
        if self.max_file_bytes is not None and self._bytes + size > self.max_file_bytes and self._bytes:
            self._rotate()
            if self._file is None:
                return
        try:
            self._file.write(line)
            self._file.flush()
        except OSError as exc:
            self._fail(exc)
            return
        self._bytes += size

    def _open_file(self, rotated: bool) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._file = self.path.open("wb")
        except OSError as exc:
            self._fail(exc)
            return
        self._bytes = 0
        header = dict(self._header, rotated=True) if rotated else self._header
        self._write(dumps(header) + b"\n")

    def _rotate(self) -> None:
        """The file is full: it becomes <name>.1 (replacing the one before) and a new one starts."""
        self._close_file()
        try:
            self.path.replace(self.path.with_name(self.path.name + ".1"))
        except OSError as exc:
            self._fail(exc)
            return
        self._open_file(rotated=True)

    def _close_file(self) -> None:
        file, self._file = self._file, None
        if file is not None:
            try:
                file.close()
            except OSError:
                pass

    def _fail(self, exc: OSError) -> None:
        if not self.failed:
            _log.warning("Stopped recording the station trace %s: %s", self.path, exc)
        self.failed = True
        self._close_file()


def prune_traces(folder: Path, days: int = RETENTION_DAYS, now: Optional[dt.datetime] = None) -> List[Path]:
    """Deletes the traces in `folder` last written more than `days` ago; returns them. Never raises."""
    cutoff = ((now or dt.datetime.now()) - dt.timedelta(days=days)).timestamp()
    removed = []
    try:
        candidates = list(Path(folder).glob(TRACE_GLOB))
    except OSError:
        return removed
    for path in candidates:
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
                removed.append(path)
        except OSError:
            pass
    return removed


# ---- reading -----------------------------------------------------------------------------------------------------

_ENVELOPE = ("t_ms", "conn", "dir", "msg", "event", "reason", "deliberate", "truncated_bytes", "not_json")


def _int(value: Any) -> Optional[int]:
    """An integer that isn't a bool (JSON true is no seq or id)."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


@dataclass(frozen=True)
class TraceRecord:
    """One line of a trace (not the header). `fields` holds a UI breadcrumb's own fields."""
    t_ms: int
    conn: int
    direction: str                            # TX, RX, LINK or UI
    msg: Optional[Dict[str, Any]] = None      # the JSON-RPC message (TX, RX)
    event: str = ""                           # LINK: OPENED or CLOSED; UI: what the user did
    reason: str = ""                          # LINK CLOSED: why
    deliberate: bool = False                  # LINK CLOSED: the client closed it on purpose
    truncated_bytes: Optional[int] = None     # RX/TX kept only as a summary: the frame's size
    not_json: Optional[str] = None            # RX that wasn't JSON: its start
    fields: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_json(cls, raw: Dict[str, Any]) -> "TraceRecord":
        """Raises ValueError when the line isn't a record."""
        t_ms, conn, direction = _int(raw.get("t_ms")), _int(raw.get("conn")), raw.get("dir")
        msg = raw.get("msg")
        if t_ms is None or conn is None or direction not in (TX, RX, LINK, UI):
            raise ValueError("it has no t_ms, conn or dir")
        if msg is not None and not isinstance(msg, dict):
            raise ValueError("its msg isn't a JSON object")
        not_json = raw.get("not_json")
        return cls(t_ms, conn, direction, msg, str(raw.get("event") or ""), str(raw.get("reason") or ""),
                   raw.get("deliberate") is True, _int(raw.get("truncated_bytes")),
                   not_json if isinstance(not_json, str) else None,
                   {k: v for k, v in raw.items() if k not in _ENVELOPE})

    def to_json(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"t_ms": self.t_ms, "conn": self.conn, "dir": self.direction}
        for key, value, absent in (("event", self.event, ""), ("reason", self.reason, ""),
                                   ("deliberate", self.deliberate, False),
                                   ("truncated_bytes", self.truncated_bytes, None),
                                   ("not_json", self.not_json, None)):
            if value != absent:
                out[key] = value
        out.update(self.fields)
        if self.msg is not None:
            out["msg"] = self.msg
        return out

    @property
    def method(self) -> Optional[str]:
        method = (self.msg or {}).get("method")
        return method if isinstance(method, str) else None

    @property
    def request_id(self) -> Any:
        return (self.msg or {}).get("id")

    @property
    def is_request(self) -> bool:
        return self.direction == TX and self.method is not None and self.request_id is not None

    @property
    def is_reply(self) -> bool:
        return self.direction == RX and self.msg is not None and self.method is None and "id" in self.msg

    @property
    def is_event(self) -> bool:
        return self.direction == RX and self.method is not None

    @property
    def params(self) -> Any:
        return (self.msg or {}).get("params")

    @property
    def seq(self) -> Optional[int]:
        params = self.params
        return _int(params.get("seq")) if self.is_event and isinstance(params, dict) else None

    @property
    def opened(self) -> bool:
        return self.direction == LINK and self.event == OPENED

    @property
    def lost(self) -> bool:
        """The connection ended without the client choosing to end it."""
        return self.direction == LINK and self.event == CLOSED and not self.deliberate


@dataclass
class Trace:
    """A trace read back: its header, its records in order, and what couldn't be read (as warnings)."""
    header: Dict[str, Any]
    records: List[TraceRecord]
    warnings: List[str] = field(default_factory=list)

    def by_dir(self, direction: str) -> Iterator[TraceRecord]:
        return (r for r in self.records if r.direction == direction)

    def replies(self) -> Dict[int, int]:
        """Which record answers which: the index of each reply -> the index of its request (same conn and id).
        A reply with no request recorded before it (one to a request from before a rotation) isn't listed."""
        asked: Dict[Any, int] = {}
        answers: Dict[int, int] = {}
        for index, record in enumerate(self.records):
            if record.is_request:
                asked[(record.conn, _key(record.request_id))] = index
            elif record.is_reply:
                request = asked.pop((record.conn, _key(record.request_id)), None)
                if request is not None:
                    answers[index] = request
        return answers

    def write(self, path: Path) -> None:
        """Writes the trace back as JSON Lines (a header first, if it has one)."""
        write_records(path, self.header, self.records)


def _key(value: Any) -> Any:
    return (type(value).__name__, value) if isinstance(value, (int, str)) else repr(value)


def write_records(path: Path, header: Dict[str, Any], records: Iterable[TraceRecord]) -> None:
    lines = [dumps(header) + b"\n"] if header else []
    lines += [dumps(r.to_json()) + b"\n" for r in records]
    Path(path).write_bytes(b"".join(lines))


def read_trace(path: Path) -> Trace:
    """Reads a trace. A line that isn't JSON (the last one, when the process was killed while writing it), or
    isn't a record, is skipped with a warning; so is a header left by rotation partway through."""
    header: Dict[str, Any] = {}
    records: List[TraceRecord] = []
    warnings: List[str] = []
    name = Path(path).name
    lines = Path(path).read_bytes().split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            raw = loads(line)
        except ValueError:   # orjson.JSONDecodeError is one; so is a line cut off partway through a character
            where = "the last line" if number == len(lines) else f"line {number}"
            warnings.append(f"Skipped {where} of {name}: it isn't whole JSON (cut off when writing?)")
            continue
        if not isinstance(raw, dict):
            warnings.append(f"Skipped line {number} of {name}: not a JSON object")
        elif raw.get("kind") == "header":
            if not header:
                header = raw
        else:
            try:
                records.append(TraceRecord.from_json(raw))
            except ValueError as exc:
                warnings.append(f"Skipped line {number} of {name}: {exc}")
    return Trace(header, records, warnings)
