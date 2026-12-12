"""SyncClient: a blocking client for scripts, notebooks and command-line tools that have no event loop.

    from station_client.sync import SyncClient

    with SyncClient("127.0.0.1", 47800, client="my-tool") as station:
        print(station.hello["release_id"])
        value = station.call("registers.read", pos=1, name="BUFC.LPMODE")

It is a Link (link.py) run on a ThreadScheduler of its own, so it keeps everything the Link does: reconnecting
with backoff, the heartbeat, subscribing again after a reconnect. Opening it does section 4's first step, sys.hello,
and refuses a station that speaks another protocol; a tool subscribes (subscribe()) and fetches sys.status itself
if it needs them.

- call() blocks until the reply and returns the raw JSON result, or raises the station's ApiError. Checking the
  result against station_protocol's types is the caller's, as with Link (station_protocol.method.read_result).
- Events and link changes go to `on_event(note, gap)` and `on_change(change)`, called on the client's own thread.
  They must not call call() (it would wait for the thread it is running on: it raises instead).
- After a reconnect it says hello again and `hello` holds the new answer (the station may have restarted).
- `trace_dir` records the wire into that folder the way the GUI's flight recorder does: a new trace_<time>_<pid>.jsonl
  each run, capped, old ones pruned, readable with sibench-trace. Or pass any `tracer` (trace.py) of your own, such
  as a lossless TraceRecorder. Either is closed with the client; `trace_path` says where the trace went.

call() and subscribe() may be called from any thread.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

from station_client.connection import GRACE_MS
from station_client.link import OPENED, Link, LinkChange
from station_client.threads import ThreadScheduler
from station_client.trace import TraceRecorder, WireTracer
from station_protocol import PROTOCOL_VERSION, jsonrpc
from station_protocol.errors import ApiError, ErrorCode

DEFAULT_TIMEOUT_MS = 10_000
# How much longer than timeout_ms + GRACE_MS call() waits for the Link's own answer before giving up on it. The Link
# always answers (a reply, the station's timeout, or its own client-side one), so this only guards against a bug.
_WAIT_MARGIN_S = 5.0


class SyncClient:
    """See the module docstring. `client` is what the tool calls itself in sys.hello. Use it as a context
    manager, or open() and close() it."""

    def __init__(self, host: str, port: int, client: str, timeout_ms: int = DEFAULT_TIMEOUT_MS,
                 on_event: Optional[Callable[[jsonrpc.Notification, bool], None]] = None,
                 on_change: Optional[Callable[[LinkChange], None]] = None,
                 tracer: Optional[WireTracer] = None, trace_dir: Union[str, Path, None] = None,
                 protocol: int = PROTOCOL_VERSION, **link_options: Any) -> None:
        if tracer is not None and trace_dir is not None:
            raise ValueError("Pass tracer or trace_dir, not both")
        if trace_dir is not None:
            tracer = TraceRecorder.flight_recorder(Path(trace_dir).expanduser(), client=client, protocol=protocol,
                                                   host=host, port=port)
        self.trace_path: Optional[Path] = tracer.path if isinstance(tracer, TraceRecorder) else None
        self.client = client
        self.timeout_ms = timeout_ms
        self.protocol = protocol
        self.hello: Dict[str, Any] = {}   # the station's last sys.hello answer
        self._on_event = on_event
        self._on_change = on_change
        self._closed = False
        self._scheduler = ThreadScheduler(f"station-sync-{client}").start()
        self._link = Link(host, port, self._scheduler, self._post, client,
                          self._notified, self._changed, protocol=protocol, tracer=tracer, **link_options)

    def _post(self, fn: Callable[[], None]) -> None:
        """Runs fn on the client's thread, where everything the Link does runs."""
        self._scheduler.later(0, fn)

    # ---- lifetime ----------------------------------------------------------------------------------------

    def open(self) -> "SyncClient":
        """Connects and says hello, blocking. Raises ApiError when the station can't be reached or speaks another
        protocol; the client is closed then."""
        try:
            self._scheduler.run(self._link.open, timeout=_WAIT_MARGIN_S + 10)
            self.hello = self.call("sys.hello", client=self.client, protocol=self.protocol)
            if self.hello.get("protocol") != self.protocol:
                raise ApiError(ErrorCode.INTERNAL, f"The station speaks protocol {self.hello.get('protocol')} and "
                               f"this client speaks protocol {self.protocol}. They aren't compatible.")
        except BaseException:
            self.close()
            raise
        return self

    def close(self) -> None:
        """Ends the link for good (pending calls fail) and stops the client's thread. Safe to call twice."""
        if self._closed:
            return
        self._closed = True
        try:
            self._scheduler.run(self._link.close)
        except TimeoutError:
            pass   # the thread is stuck: stopping it below is all that's left
        finally:
            self._scheduler.stop()

    def __enter__(self) -> "SyncClient":
        return self.open()

    def __exit__(self, *_: Any) -> None:
        self.close()

    @property
    def state(self) -> str:
        """The link's state: link.IDLE, CONNECTING, OPEN, WAITING or CLOSED."""
        return self._link.state

    @property
    def errors(self) -> List[BaseException]:
        """Exceptions raised on the client's thread, by on_event and on_change too (a test checks it's empty)."""
        return self._scheduler.errors

    # ---- calls -------------------------------------------------------------------------------------------

    def call(self, method: str, /, timeout_ms: Optional[int] = None, **params: Any) -> Any:
        """Sends `method` with `params` and waits for the reply: the raw JSON result, or raises its ApiError.
        `timeout_ms` (default: the client's) is sent as _meta.timeout_ms."""
        return self._wait(method, timeout_ms, lambda done, ms: self._link.request(method, params, ms, done))

    def subscribe(self, topics: List[str], timeout_ms: Optional[int] = None) -> None:
        """sys.subscribe; the link asks for the same topics again after a reconnect."""
        self._wait("sys.subscribe", timeout_ms, lambda done, ms: self._link.subscribe(list(topics), ms, done))

    def _wait(self, method: str, timeout_ms: Optional[int],
              send: Callable[[Callable[[Any, Optional[ApiError]], None], int], None]) -> Any:
        if self._scheduler.on_thread:
            raise RuntimeError(f"{method} was called from on_event or on_change, which run on the client's thread; "
                               "call it from another thread")
        if self._closed:   # the client's thread is gone: nothing would ever send it
            raise ApiError(ErrorCode.INTERNAL, "The connection to the station was closed")
        ms = self.timeout_ms if timeout_ms is None else timeout_ms
        answered = threading.Event()
        box: List[Any] = []

        def done(result: Any, error: Optional[ApiError]) -> None:
            box.append((result, error))
            answered.set()

        self._scheduler.later(0, lambda: send(done, ms))
        if not answered.wait(ms / 1000 + GRACE_MS / 1000 + _WAIT_MARGIN_S):
            raise ApiError(ErrorCode.TIMEOUT, f"No answer to {method}",
                           {"still_running": False, "client_side": True})
        result, error = box[0]
        if error is not None:
            raise error
        return result

    # ---- from the link (on the client's thread) ----------------------------------------------------------

    def _notified(self, note: jsonrpc.Notification, gap: bool) -> None:
        if self._on_event is not None:
            self._on_event(note, gap)

    def _changed(self, change: LinkChange) -> None:
        if change.kind == OPENED and change.reconnect:
            self._link.request("sys.hello", {"client": self.client, "protocol": self.protocol}, self.timeout_ms,
                               self._hello_again)
        if self._on_change is not None:
            self._on_change(change)

    def _hello_again(self, result: Any, error: Optional[ApiError]) -> None:
        if error is None and isinstance(result, dict):
            self.hello = result
