"""ReplayStationServer: a station that answers from a recorded trace (station_client/trace.py), over TCP.

It plays back what a station sent, so the real ApiStationGateway and the real window can be run against a real
station's replies, register trees and timing with no station and no boards: `sibench --backend replay --trace
<file>`, or the cassette tests (tests/e2e/test_replay_cassettes.py). It never sends anything to hardware: it only
answers. (Running a workflow on a bench again is what actions and sequences are for.)

How a trace becomes a script:
- Each recorded connection (`conn`) is one script; the n-th connection the client makes plays the n-th script. A
  connection the trace saw lost (a `closed` link record that isn't `deliberate`) is dropped at the same point. A
  rotated trace starts partway through a connection: that connection's script starts at its first record.
- Each recorded request is paired with its reply. Events, frames that weren't JSON, and the drop are tied to the
  request recorded just before them (or to the connection opening), at the same offset: when that request comes
  in, they follow it. What shares an offset goes in the order it was recorded, so an activity.finished recorded
  before its tests.run reply is replayed before it again, even in the same millisecond. A reply whose request
  isn't in the trace (it came before a rotation) is skipped, with a warning.
- A request is matched by its method and parameters (call options, `_meta`, left out), not by its id: a
  heartbeat or a different timing can shift ids. Same method and parameters twice: the recordings play in order.
  The reply goes back with the live request's id; ids the station handed out (sub_id, session_id) are the
  recorded ones, so the client asks with those and matches again.
- Event `seq` numbers are renumbered for the live connection, keeping recorded gaps (lost events) as gaps.

`strict` (tests): a request with no recording left gets an INTERNAL error, and is listed in `mismatches`; a
second connection the trace didn't have is closed at once. Not strict (interactive): such a request gets the
last recorded reply to the same method and parameters if there is one, and a client may reconnect more times
than the trace did (it plays the last connection again).

`speed` scales the recorded delays: 1 is real time, 0.25 slow motion, 0 as fast as possible (in order).

The server plays on a thread of its own; `mismatches`, `warnings` and `unplayed()` may be read from any thread.
"""

from __future__ import annotations

import collections
import enum
import math
import socket
import struct
import threading
from dataclasses import dataclass, field
from pathlib import Path
from types import TracebackType
from typing import Any, Deque, Dict, List, Optional, Tuple, Type, Union

from station_client.threads import ThreadScheduler
from station_client.trace import Trace, dumps, read_trace
from station_protocol import jsonrpc
from station_protocol.errors import ApiError, ErrorCode
from station_protocol.framing import FrameError, FrameReader, decode_body, encode_frame

Key = Tuple[str, str]   # (method, its parameters as canonical JSON)
MIN_SPEED = 0.01        # slower than this, a recorded second would be a timer too long for the thread to wait on


def request_key(method: str, params: Any) -> Key:
    """What a request is matched by: its method and parameters, without call options (_meta)."""
    if isinstance(params, dict):
        params = {k: v for k, v in params.items() if k != jsonrpc.META}
    return method, dumps(params, sort_keys=True).decode("utf-8")


class Action(enum.Enum):
    SEND = "send"          # a JSON-RPC message
    SEND_RAW = "send_raw"  # a frame that wasn't JSON, as it was
    DROP = "drop"          # the connection was lost


@dataclass(frozen=True)
class _Follow:
    """Something the station did `offset_ms` after a request (or after the connection opened). `order` is its
    record's place in the trace: what shares an offset goes in that order."""
    offset_ms: int
    order: int
    action: Action
    message: Any = None                    # SEND: a JSON-RPC message; SEND_RAW: bytes
    truncated_bytes: Optional[int] = None  # SEND: the trace kept only a summary of a message this big


@dataclass
class _Step:
    """One recorded request, its reply, and what followed it."""
    conn: int
    t_ms: int
    method: str
    request_id: Any
    reply: Optional[_Follow] = None
    follows: List[_Follow] = field(default_factory=list)
    played: bool = False


@dataclass
class _Script:
    """One recorded connection."""
    conn: int
    on_open: List[_Follow] = field(default_factory=list)
    steps: Dict[Key, Deque[_Step]] = field(default_factory=dict)
    order: List[_Step] = field(default_factory=list)


def build_scripts(trace: Trace) -> Tuple[List[_Script], List[str]]:
    """The trace's connections as scripts, in order, and warnings about what couldn't be played (see the module
    docstring)."""
    scripts: Dict[int, _Script] = {}
    anchors: Dict[int, Tuple[int, List[_Follow]]] = {}   # conn -> (t_ms, where what comes next goes)
    steps: Dict[int, _Step] = {}                          # index of a request record -> its step
    replies = trace.replies()
    warnings: List[str] = []
    for index, record in enumerate(trace.records):
        if record.direction == "ui" or record.conn <= 0:
            continue   # a breadcrumb, or before any connection opened
        if record.opened or record.conn not in scripts:
            script = scripts[record.conn] = _Script(record.conn)
            anchors[record.conn] = (record.t_ms, script.on_open)
            if record.opened:
                continue
        script = scripts[record.conn]
        anchor_t, follows = anchors[record.conn]
        if record.is_request:
            assert record.method is not None
            step = _Step(record.conn, record.t_ms, record.method, record.request_id)
            script.steps.setdefault(request_key(record.method, record.params or {}), collections.deque()).append(step)
            script.order.append(step)
            steps[index] = step
            anchors[record.conn] = (record.t_ms, step.follows)
        elif index in replies:
            step = steps[replies[index]]
            step.reply = _Follow(record.t_ms - step.t_ms, index, Action.SEND, record.msg, record.truncated_bytes)
        elif record.is_event:
            follows.append(_Follow(record.t_ms - anchor_t, index, Action.SEND, record.msg, record.truncated_bytes))
        elif record.not_json is not None:
            follows.append(_Follow(record.t_ms - anchor_t, index, Action.SEND_RAW, record.not_json.encode("utf-8")))
        elif record.is_reply:
            warnings.append(f"Skipped a reply to request {record.request_id} on connection {record.conn}: the trace "
                            "doesn't have that request (it was sent before the trace was rotated?)")
        elif record.lost:
            follows.append(_Follow(record.t_ms - anchor_t, index, Action.DROP))
    return [scripts[n] for n in sorted(scripts)], warnings


class _Live:
    """One client connection and the script it plays."""

    def __init__(self, sock: socket.socket, number: int, script: Optional[_Script]) -> None:
        self.sock = sock
        self.number = number
        self.script = script
        self.open = True
        self.ids: Dict[Any, Any] = {}    # recorded request id -> this connection's id for the same request
        self.recorded_seq = 0
        self.seq = 0
        self._lock = threading.Lock()

    def send(self, message: Dict[str, Any]) -> None:
        try:
            frame = encode_frame(message)
        except (FrameError, ValueError, TypeError):
            self.close()
            return
        self.send_frame(frame)

    def send_raw(self, body: bytes) -> None:
        self.send_frame(struct.pack(">I", len(body)) + body)

    def send_frame(self, frame: bytes) -> None:
        if not self.open:
            return
        try:
            with self._lock:
                self.sock.sendall(frame)
        except OSError:
            self.close()

    def close(self) -> None:
        self.open = False
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


class ReplayStationServer:
    """See the module docstring. start() binds and listens; `address` is where (port 0 picks a free one). As a
    context manager it starts (if it hasn't) and stops."""

    def __init__(self, trace: Union[Trace, Path, str], host: str = "127.0.0.1", port: int = 0, speed: float = 0.0,
                 strict: bool = True) -> None:
        """Raises ValueError for a speed that isn't 0 or a number from MIN_SPEED up. A trace file that can't be
        read raises the OSError."""
        if not math.isfinite(speed) or speed < 0 or 0 < speed < MIN_SPEED:
            raise ValueError(f"The replay speed must be 0 (as fast as possible) or at least {MIN_SPEED:g}, not {speed:g}")
        self.trace = trace if isinstance(trace, Trace) else read_trace(Path(trace))
        self.scripts, warnings = build_scripts(self.trace)
        self.speed = speed
        self.strict = strict
        self._lock = threading.Lock()   # guards what's read from other threads: the lists and `played`
        self._mismatches: List[str] = []
        self._warnings: List[str] = list(self.trace.warnings) + warnings
        self.connections: List[_Live] = []
        self._last: Dict[Key, _Step] = {}           # the last step played for each request, for non-strict reuse
        self._host, self._port = host, port
        self._listener: Optional[socket.socket] = None
        self._accepted = 0
        self._stopping = False
        self.scheduler = ThreadScheduler("replay-station")

    @property
    def address(self) -> Tuple[str, int]:
        assert self._listener is not None, "start() the server first"
        host, port = self._listener.getsockname()[:2]
        return host, port

    @property
    def mismatches(self) -> List[str]:
        """Requests the trace had no reply for, and connections it didn't have."""
        with self._lock:
            return list(self._mismatches)

    @property
    def warnings(self) -> List[str]:
        """What in the trace couldn't be read or played."""
        with self._lock:
            return list(self._warnings)

    def unplayed(self) -> List[str]:
        """The recorded requests no client asked for (yet), as "conn N: method"."""
        with self._lock:
            return [f"conn {step.conn}: {step.method}" for script in self.scripts for step in script.order
                    if not step.played]

    def start(self) -> "ReplayStationServer":
        self.scheduler.start()
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((self._host, self._port))
        listener.listen()
        self._listener = listener
        threading.Thread(target=self._accept_loop, name="replay-station-accept", daemon=True).start()
        return self

    def stop(self) -> None:
        self._stopping = True
        if self._listener is not None:
            self._listener.close()
        for live in list(self.connections):
            live.close()
        self.scheduler.stop()

    def __enter__(self) -> "ReplayStationServer":
        return self if self._listener is not None else self.start()

    def __exit__(self, exc_type: Optional[Type[BaseException]], exc: Optional[BaseException],
                 tb: Optional[TracebackType]) -> None:
        self.stop()

    # ---- sockets (accept and reader threads) -------------------------------------------------------------

    def _accept_loop(self) -> None:
        assert self._listener is not None
        while not self._stopping:
            try:
                sock, _ = self._listener.accept()
            except OSError:
                return
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            number = self._accepted = self._accepted + 1
            threading.Thread(target=self._read_loop, args=(sock, number), name=f"replay-station-conn-{number}",
                             daemon=True).start()

    def _read_loop(self, sock: socket.socket, number: int) -> None:
        try:
            live = self.scheduler.run(lambda: self._opened(sock, number))
        except TimeoutError:   # stopped meanwhile
            sock.close()
            return
        reader = FrameReader()
        try:
            while live.open:
                data = sock.recv(65536)
                if not data:
                    break
                for body in reader.feed(data):
                    self.scheduler.later(0, lambda b=body: self._handle(live, b))
        except (FrameError, OSError):
            pass
        live.close()

    # ---- playing (scheduler thread) -----------------------------------------------------------------------

    def _mismatch(self, text: str) -> None:
        with self._lock:
            self._mismatches.append(text)

    def _opened(self, sock: socket.socket, number: int) -> _Live:
        if number <= len(self.scripts):
            script: Optional[_Script] = self.scripts[number - 1]
        elif not self.strict and self.scripts:
            script = self.scripts[-1]
        else:
            script = None
        live = _Live(sock, number, script)
        self.connections.append(live)
        if script is None:
            self._mismatch(f"connection {number}: the trace has only {len(self.scripts)}")
            live.close()
        else:
            self._play(live, script.on_open)
        return live

    def _handle(self, live: _Live, body: bytes) -> None:
        if not live.open:
            return
        try:
            message = decode_body(body)
            request = jsonrpc.read_request(message)
        except (FrameError, jsonrpc.ProtocolError) as exc:
            self._mismatch(f"connection {live.number}: a request that can't be read ({exc})")
            return
        if request.is_notification:
            return
        key = request_key(request.method, message.get("params", {}))
        assert live.script is not None
        queue = live.script.steps.get(key)
        if queue:
            step = queue.popleft()
            with self._lock:
                step.played = True
            self._last[key] = step
            live.ids[step.request_id] = request.id
            self._play(live, step.follows, step, request.id)
            return
        reused = None if self.strict else self._last.get(key)
        if reused is not None and reused.reply is not None:
            self._play(live, [], reused, request.id)
            return
        text = f"The replayed trace has no reply left for {request.method} {key[1]}"
        self._mismatch(f"connection {live.number}: {request.method} {key[1]}")
        live.send(jsonrpc.error_reply(request.id, jsonrpc.error_object(ApiError(ErrorCode.INTERNAL, text))))

    def _play(self, live: _Live, follows: List[_Follow], step: Optional[_Step] = None, live_id: Any = None) -> None:
        """Sends a step's reply and what followed it, each at its recorded offset (scaled by speed), in the order
        they were recorded."""
        timeline = list(follows)
        if step is not None and step.reply is not None:
            timeline.append(_Follow(step.reply.offset_ms, step.reply.order, Action.SEND,
                                    dict(step.reply.message or {}, id=live_id), step.reply.truncated_bytes))
        for follow in sorted(timeline, key=lambda f: (f.offset_ms, f.order)):
            delay = 0 if self.speed == 0 else int(follow.offset_ms / self.speed)
            self.scheduler.later(delay, lambda f=follow: self._do(live, f))

    def _do(self, live: _Live, follow: _Follow) -> None:
        if not live.open:
            return
        if follow.action == Action.DROP:
            live.close()
            return
        if follow.action == Action.SEND_RAW:
            live.send_raw(follow.message)
            return
        message: Dict[str, Any] = follow.message
        if follow.truncated_bytes is not None:
            if "method" in message:   # an event kept only as a summary: nothing to send
                with self._lock:
                    self._warnings.append(f"Skipped a {message['method']} event the trace kept only as a summary")
                return
            message = jsonrpc.error_reply(message.get("id"), jsonrpc.error_object(ApiError(
                ErrorCode.INTERNAL, f"The trace kept only a summary of this reply ({follow.truncated_bytes} "
                                    "bytes); record with --record-trace to keep it whole")))
        elif "method" in message:
            message = self._renumbered(live, message)
        live.send(message)

    @staticmethod
    def _renumbered(live: _Live, message: Dict[str, Any]) -> Dict[str, Any]:
        """An event with this connection's seq (recorded gaps kept) and, for call.late, its request id."""
        params = message.get("params")
        if not isinstance(params, dict):
            return message
        params = dict(params)
        recorded = params.get("seq")
        if isinstance(recorded, int) and not isinstance(recorded, bool):
            step = recorded - live.recorded_seq if live.recorded_seq and recorded > live.recorded_seq else 1
            live.recorded_seq = max(live.recorded_seq, recorded)
            live.seq += step
            params["seq"] = live.seq
        data = params.get("data")
        if message.get("method") == "call.late" and isinstance(data, dict):
            late_id = data.get("request_id")
            if isinstance(late_id, (int, str)) and late_id in live.ids:
                params["data"] = dict(data, request_id=live.ids[late_id])
        return dict(message, params=params)
