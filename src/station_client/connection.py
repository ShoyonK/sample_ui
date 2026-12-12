"""Connection: one TCP connection to the station, with its requests in flight.

A reader thread turns bytes into frames and hands each frame to `post`, which runs it on the owner's thread (in
the SiBench GUI, the GUI thread). Everything else (sending, matching replies, deadlines, the closed state) happens
on that thread too, so only the socket is shared with the reader.

A request's outcome arrives through its `done(result, error)` callback: the raw JSON result and None, or None and
an ApiError. It is called exactly once.

A `tracer` (station_client/trace.py) is told what crosses the wire: each request as it's sent, each message as
it's dispatched, and the connection opening and ending. Without one, nothing is recorded.
"""

from __future__ import annotations

import itertools
import socket
import struct
import sys
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

from station_client.timers import Cancellable, Post, Timers
from station_client.trace import WireTracer
from station_protocol import jsonrpc
from station_protocol.errors import ApiError, ErrorCode
from station_protocol.framing import FrameError, FrameReader, decode_body, encode_frame

GRACE_MS = 2000   # how long past timeout_ms the client waits for the station's own timeout reply
# Requests are sent on the owner's thread (the GUI thread). A station that stops reading (hung, or its machine
# frozen) lets the socket's send buffer fill, and a plain sendall() would then block that thread for good: the
# whole app freezes. With this limit the send fails instead, and the connection is ended as lost.
SEND_TIMEOUT_S = 10.0

Done = Callable[[Any, Optional[ApiError]], None]


@dataclass
class _Pending:
    done: Done
    method: str
    deadline: Cancellable


class Connection:
    """See the module docstring. `on_notification` gets each event; `on_closed(reason)` runs once when the
    connection ends, after every pending request has failed."""

    def __init__(self, host: str, port: int, timers: Timers, post: Post,
                 on_notification: Callable[[jsonrpc.Notification], None],
                 on_closed: Callable[[str], None], connect_timeout_s: float = 5.0,
                 send_timeout_s: float = SEND_TIMEOUT_S, tracer: Optional[WireTracer] = None) -> None:
        self.host, self.port = host, port
        self._tracer = tracer
        self._timers = timers
        self._post = post
        self._on_notification = on_notification
        self._on_closed = on_closed
        self._connect_timeout_s = connect_timeout_s
        self._send_timeout_s = send_timeout_s
        self._sock: Optional[socket.socket] = None
        self._send_lock = threading.Lock()
        self._ids = itertools.count(1)
        self._pending: Dict[int, _Pending] = {}
        self.closed_reason = ""          # set once the connection has ended
        self.last_received = 0.0         # time.monotonic() of the last bytes from the station (the heartbeat)
        self._closing = False

    @property
    def is_open(self) -> bool:
        return self._sock is not None and not self.closed_reason

    def open(self) -> None:
        """Connects, blocking the calling thread. Raises ApiError(INTERNAL) when the station can't be reached;
        requests then fail with that reason."""
        try:
            sock = self._connect()
        except ApiError as exc:
            self.closed_reason = exc.message
            raise
        self._opened(sock)

    def open_async(self, on_done: Callable[[Optional[ApiError]], None]) -> None:
        """Connects on a thread of its own, so the owner's thread never waits for it; on_done(None or the error)
        is posted back."""
        def attempt() -> None:
            try:
                sock = self._connect()
            except ApiError as exc:
                # bound now: `exc` is gone after the except block
                self._post(lambda error=exc: self._failed_open(error, on_done))
                return
            self._post(lambda: self._finish_open(sock, on_done))
        threading.Thread(target=attempt, name="station-connect", daemon=True).start()

    def _failed_open(self, error: ApiError, on_done: Callable[[Optional[ApiError]], None]) -> None:
        if not self._closing:
            self.closed_reason = error.message
        on_done(error)

    def _finish_open(self, sock: socket.socket, on_done: Callable[[Optional[ApiError]], None]) -> None:
        # Closed, or shut down as lost (Link.drop), while the attempt was running: opening it now would leak this
        # socket and its reader thread on a connection its owner has already given up on
        if self._closing or self.closed_reason:
            sock.close()
            on_done(ApiError(ErrorCode.INTERNAL, self.closed_reason or "The connection was closed"))
            return
        self._opened(sock)
        on_done(None)

    def _connect(self) -> socket.socket:
        try:
            sock = socket.create_connection((self.host, self.port), timeout=self._connect_timeout_s)
        except OSError as exc:
            reason = f"Can't reach the station at {self.host}:{self.port}: {exc}"   # set by the owner's thread
            raise ApiError(ErrorCode.INTERNAL, reason, {"station": f"{self.host}:{self.port}"}) from None
        # Blocking, with no timeout: the reader thread waits in recv() for as long as the station is quiet (the
        # heartbeat finds a dead one). settimeout() would limit recv() too, so sends get their own OS-level limit.
        sock.settimeout(None)
        _set_send_timeout(sock, self._send_timeout_s)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)   # the OS notices a peer that vanished
        return sock

    def _opened(self, sock: socket.socket) -> None:
        self._sock = sock
        self.closed_reason = ""
        self.last_received = time.monotonic()
        if self._tracer is not None:
            self._tracer.on_link("opened")
        threading.Thread(target=self._read_loop, args=(sock,), name="station-reader", daemon=True).start()

    def shutdown(self, reason: str) -> None:
        """Ends the connection as lost (on_closed runs): e.g. the heartbeat found the station stopped answering."""
        self._shutdown(reason)

    def close(self) -> None:
        """Closes the connection on purpose. Pending requests fail; on_closed doesn't run."""
        self._closing = True
        self._shutdown("The connection to the station was closed")

    # ---- requests (owner's thread) ----------------------------------------------------------------------------

    def request(self, method: str, params: Dict[str, Any], timeout_ms: int, done: Done) -> None:
        """Sends one request; `done` gets the raw JSON result or an ApiError."""
        if not self.is_open:
            done(None, ApiError(ErrorCode.INTERNAL, self.closed_reason or "Not connected to the station"))
            return
        request_id = next(self._ids)
        deadline = self._timers.later(timeout_ms + GRACE_MS, lambda: self._post(lambda: self._expire(request_id)))
        self._pending[request_id] = _Pending(done, method, deadline)
        message = jsonrpc.request(request_id, method, params, timeout_ms)
        try:
            frame = encode_frame(message)
        except (FrameError, TypeError, ValueError) as exc:
            self._settle(request_id, error=ApiError(ErrorCode.INVALID_PARAMS, f"Can't send {method}: {exc}"))
            return
        if self._tracer is not None:   # before sending: a send that breaks the connection follows its request
            self._tracer.on_tx(message)
        try:
            with self._send_lock:
                assert self._sock is not None
                self._sock.sendall(frame)
        except OSError as exc:   # the send timeout too: part of a frame may have gone, so the stream is spoilt
            self._shutdown(f"Lost the connection to the station: {exc}")

    def _expire(self, request_id: int) -> None:
        pending = self._pending.get(request_id)
        if pending is not None:
            self._settle(request_id, error=ApiError(
                ErrorCode.TIMEOUT, f"The station didn't answer {pending.method} in time",
                {"still_running": None, "client_side": True, "request_id": request_id}))

    def _settle(self, request_id: Any, result: Any = None, error: Optional[ApiError] = None) -> None:
        pending = self._pending.pop(request_id, None)
        if pending is None:
            return   # a reply that came after the client gave up, or an id that was never ours
        pending.deadline.cancel()
        pending.done(result if error is None else None, error)

    # ---- incoming (reader thread, then owner's thread) ---------------------------------------------------------

    def _read_loop(self, sock: socket.socket) -> None:
        reader = FrameReader()
        reason = "The station closed the connection"
        try:
            while True:
                data = sock.recv(65536)
                if not data:
                    break
                self.last_received = time.monotonic()
                for body in reader.feed(data):
                    self._post(lambda b=body: self._dispatch(b))
        except FrameError as exc:
            reason = f"The station sent a frame that can't be read ({exc})"
        except OSError as exc:
            reason = f"Lost the connection to the station: {exc}"
        self._post(lambda: self._shutdown(reason))

    def _dispatch(self, body: bytes) -> None:
        if self.closed_reason:   # queued before the connection ended
            return
        try:
            decoded = decode_body(body)
        except FrameError as exc:
            if self._tracer is not None:
                self._tracer.on_rx_invalid(body)
            self._shutdown(f"The station sent a message that isn't JSON-RPC 2.0 ({exc})")
            return
        if self._tracer is not None:   # before it's read: one that isn't JSON-RPC is recorded too
            self._tracer.on_rx(decoded)
        try:
            message = jsonrpc.read_incoming(decoded)
        except jsonrpc.ProtocolError as exc:
            self._shutdown(f"The station sent a message that isn't JSON-RPC 2.0 ({exc})")
            return
        if isinstance(message, jsonrpc.Notification):
            self._on_notification(message)
        else:
            self._settle(message.id, message.result, message.error)

    def _shutdown(self, reason: str) -> None:
        if self.closed_reason:
            return
        self.closed_reason = reason
        sock, self._sock = self._sock, None
        if sock is not None and self._tracer is not None:   # only a connection that opened has an end to record
            self._tracer.on_link("closed", reason, deliberate=self._closing)
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()
        for request_id in list(self._pending):
            self._settle(request_id, error=ApiError(ErrorCode.INTERNAL, reason))
        if not self._closing:
            self._on_closed(reason)


def _set_send_timeout(sock: socket.socket, seconds: float) -> None:
    """SO_SNDTIMEO: Windows takes milliseconds as a DWORD, other systems a struct timeval."""
    if sys.platform == "win32":
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDTIMEO, max(1, int(seconds * 1000)))
    else:
        whole = int(seconds)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDTIMEO, struct.pack("ll", whole, int((seconds - whole) * 1e6)))
