"""SyncClient: a blocking client for scripts, notebooks and command-line tools that have no event loop.

    from station_client.sync import SyncClient

    with SyncClient("127.0.0.1", 47800, client="my-tool") as station:
        print(station.hello["release_id"])
        value = station.call("registers.read", pos=1, name="BUFC.LPMODE")

It is a Link (link.py) run on a ThreadScheduler of its own, so it keeps everything the Link does: reconnecting
with backoff, the heartbeat, subscribing again after a reconnect. Opening it does section 4's first step, sys.hello,
and refuses a station that speaks another protocol; a tool subscribes (subscribe()) and fetches sys.status itself
if it needs them.

- Nothing runs until open(): no thread, no socket, no trace file. A client opens once; after close(), make a new one.
- call() blocks until the reply and returns the raw JSON result, or raises the station's ApiError. Checking the
  result against station_protocol's types is the caller's, as with Link (station_protocol.method.read_result).
- A call made while the link is down and waiting to retry fails at once with the reason; it doesn't wait for the
  reconnect (Link's rule). A script that should ride out a restart retries the call itself.
- Events and link changes go to `on_event(note, gap)` and `on_change(change)`, called on the client's own thread.
  They must not call call() (it would wait for the thread it is running on: it raises instead).
- After a reconnect it says hello again and `hello` holds the new answer (the station may have restarted). If the
  station now speaks another protocol, the link is closed and every call raises that reason.
- `trace_dir` records the wire into that folder the way the GUI's flight recorder does: a new trace_<time>_<pid>.jsonl
  each run, capped, old ones pruned, readable with sibench-trace. Or pass any `tracer` (trace.py) of your own, such
  as a lossless TraceRecorder. Either is closed with the client; `trace_path` says where the trace went.

call(), subscribe() and close() may be called from any thread. close() fails every call still waiting.
"""

from __future__ import annotations

import itertools
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

from station_client.connection import GRACE_MS
from station_client.link import CLOSED, IDLE, OPENED, Link, LinkChange
from station_client.threads import ThreadScheduler
from station_client.trace import TraceRecorder, WireTracer
from station_protocol import PROTOCOL_VERSION, jsonrpc
from station_protocol.errors import ApiError, ErrorCode

DEFAULT_TIMEOUT_MS = 10_000
# How much longer than timeout_ms + GRACE_MS call() waits for the Link's own answer before giving up on it. The Link
# always answers (a reply, the station's timeout, or its own client-side one), so this only guards against a bug.
_WAIT_MARGIN_S = 5.0
_CLOSED_REASON = "The connection to the station was closed"

# what the client is in its lifetime
_NEW, _OPENING, _OPEN, _DONE = "new", "opening", "open", "done"

Done = Callable[[Any, Optional[ApiError]], None]


def _check_timeout(timeout_ms: int) -> int:
    if timeout_ms <= 0:
        raise ValueError(f"timeout_ms must be positive, not {timeout_ms}")
    return timeout_ms


class SyncClient:
    """See the module docstring. `client` is what the tool calls itself in sys.hello. Use it as a context
    manager, or open() and close() it. `link_options` go to the Link (retry_first_s, heartbeat_s...)."""

    def __init__(self, host: str, port: int, client: str, timeout_ms: int = DEFAULT_TIMEOUT_MS,
                 on_event: Optional[Callable[[jsonrpc.Notification, bool], None]] = None,
                 on_change: Optional[Callable[[LinkChange], None]] = None,
                 tracer: Optional[WireTracer] = None, trace_dir: Union[str, Path, None] = None,
                 protocol: int = PROTOCOL_VERSION, **link_options: Any) -> None:
        if tracer is not None and trace_dir is not None:
            raise ValueError("Pass tracer or trace_dir, not both")
        self.host, self.port = host, port
        self.client = client
        self.timeout_ms = _check_timeout(timeout_ms)
        self.protocol = protocol
        self.hello: Dict[str, Any] = {}           # the station's last sys.hello answer
        self.trace_path: Optional[Path] = None    # where the trace goes, once open
        self._on_event = on_event
        self._on_change = on_change
        self._tracer = tracer
        self._trace_dir = None if trace_dir is None else Path(trace_dir).expanduser()
        self._link_options = link_options
        self._scheduler: Optional[ThreadScheduler] = None
        self._link: Optional[Link] = None
        self._lock = threading.Lock()           # guards the fields below: calls, close() and open() race
        self._phase = _NEW
        self._refused = ""                      # why the station was refused after a reconnect
        self._waiting: Dict[int, Done] = {}     # calls waiting for their answer, so close() can fail them
        self._keys = itertools.count()

    # ---- lifetime ----------------------------------------------------------------------------------------

    def open(self) -> "SyncClient":
        """Connects and says hello, blocking. Raises ApiError when the station can't be reached or speaks another
        protocol (the client is closed then), and RuntimeError when it was already opened or closed."""
        with self._lock:
            if self._phase != _NEW:
                raise RuntimeError("This SyncClient was already opened; after close(), make a new one")
            self._phase = _OPENING
        try:
            if self._trace_dir is not None:
                self._tracer = TraceRecorder.flight_recorder(self._trace_dir, client=self.client,
                                                             protocol=self.protocol, host=self.host, port=self.port)
            if isinstance(self._tracer, TraceRecorder):
                self.trace_path = self._tracer.path
            scheduler = ThreadScheduler(f"station-sync-{self.client}")

            def post(fn: Callable[[], None]) -> None:   # everything the Link does runs on the client's thread
                scheduler.later(0, fn)

            # Built before the thread starts: a bad link option raises here with nothing running yet
            link = Link(self.host, self.port, scheduler, post, self.client, self._notified,
                        self._changed, protocol=self.protocol, tracer=self._tracer, **self._link_options)
            # Started, and made usable, together: close() from another thread meanwhile found no thread to stop and
            # no link to close, so this must not start one now
            with self._lock:
                if self._phase == _DONE:
                    if self._tracer is not None:   # it may have been made after close() looked
                        self._tracer.close()
                    raise ApiError(ErrorCode.INTERNAL, _CLOSED_REASON)
                self._scheduler, self._link = scheduler.start(), link
                self._phase = _OPEN
            scheduler.run(link.open, timeout=_WAIT_MARGIN_S + 10)
            self.hello = self.call("sys.hello", client=self.client, protocol=self.protocol)
            if self.hello.get("protocol") != self.protocol:
                raise ApiError(ErrorCode.INTERNAL, self._mismatch(self.hello))
        except BaseException:
            self.close()
            raise
        return self

    def close(self) -> None:
        """Ends the link for good and stops the client's thread; every call still waiting fails. Safe to call
        twice, and on a client never opened."""
        with self._lock:
            if self._phase == _DONE:
                return
            self._phase = _DONE
        scheduler, link = self._scheduler, self._link
        try:
            if scheduler is not None and link is not None:
                if link.state != CLOSED:   # a refused station already closed it
                    scheduler.run(link.close)
            elif self._tracer is not None:   # never got as far as a link, which would have closed it
                self._tracer.close()
        except TimeoutError:
            pass   # the thread is stuck: stopping it, and failing the waiting calls, is all that's left
        finally:
            if scheduler is not None:
                scheduler.stop()
            with self._lock:
                waiting, self._waiting = list(self._waiting.values()), {}
            for done in waiting:   # those the link didn't answer: queued behind the stop, or a stuck thread
                done(None, ApiError(ErrorCode.INTERNAL, self._refused or _CLOSED_REASON))

    def __enter__(self) -> "SyncClient":
        return self.open()

    def __exit__(self, *_: Any) -> None:
        self.close()

    @property
    def state(self) -> str:
        """The link's state: link.IDLE (not opened yet), CONNECTING, OPEN, WAITING or CLOSED."""
        if self._link is None:
            return CLOSED if self._phase == _DONE else IDLE
        return self._link.state

    @property
    def errors(self) -> List[BaseException]:
        """Exceptions raised on the client's thread, by on_event and on_change too (a test checks it's empty)."""
        return [] if self._scheduler is None else self._scheduler.errors

    # ---- calls -------------------------------------------------------------------------------------------

    def call(self, method: str, /, timeout_ms: Optional[int] = None, **params: Any) -> Any:
        """Sends `method` with `params` and waits for the reply: the raw JSON result, or raises its ApiError.
        `timeout_ms` (default: the client's) is sent as _meta.timeout_ms."""
        return self._wait(method, timeout_ms, lambda link, done, ms: link.request(method, params, ms, done))

    def subscribe(self, topics: List[str], timeout_ms: Optional[int] = None) -> None:
        """sys.subscribe; the link asks for the same topics again after a reconnect."""
        self._wait("sys.subscribe", timeout_ms, lambda link, done, ms: link.subscribe(list(topics), ms, done))

    def _wait(self, method: str, timeout_ms: Optional[int], send: Callable[[Link, Done, int], None]) -> Any:
        if self._scheduler is not None and self._scheduler.on_thread:
            raise RuntimeError(f"{method} was called from on_event or on_change, which run on the client's thread; "
                               "call it from another thread")
        ms = self.timeout_ms if timeout_ms is None else _check_timeout(timeout_ms)
        answered = threading.Event()
        box: List[Any] = []
        key = next(self._keys)

        def done(result: Any, error: Optional[ApiError]) -> None:
            with self._lock:
                if self._waiting.pop(key, None) is None:
                    return   # already answered (close() and the link can both get to it)
            if error is not None and self._refused:
                error = ApiError(ErrorCode.INTERNAL, self._refused)
            box.append((result, error))
            answered.set()

        # Checked and queued under the lock: close() either sees this call waiting, or it is refused here
        with self._lock:
            if self._phase != _OPEN or self._refused:
                raise ApiError(ErrorCode.INTERNAL, self._refused or {
                    _DONE: _CLOSED_REASON, _OPENING: "The client is still opening; call once open() has returned",
                }.get(self._phase, "Not connected to the station: open() it first"))
            scheduler, link = self._scheduler, self._link
            assert scheduler is not None and link is not None
            self._waiting[key] = done
            scheduler.later(0, lambda: send(link, done, ms))
        if not answered.wait(ms / 1000 + GRACE_MS / 1000 + _WAIT_MARGIN_S):
            with self._lock:
                self._waiting.pop(key, None)
            raise ApiError(ErrorCode.TIMEOUT, f"No answer to {method}",
                           {"still_running": False, "client_side": True})
        result, error = box[0]
        if error is not None:
            raise error
        return result

    # ---- from the link (on the client's thread) ----------------------------------------------------------

    def _mismatch(self, hello: Dict[str, Any]) -> str:
        return (f"The station speaks protocol {hello.get('protocol')} and this client speaks protocol "
                f"{self.protocol}. They aren't compatible.")

    def _notified(self, note: jsonrpc.Notification, gap: bool) -> None:
        if self._on_event is not None:
            self._on_event(note, gap)

    def _changed(self, change: LinkChange) -> None:
        if change.kind == OPENED and change.reconnect and self._link is not None:
            self._link.request("sys.hello", {"client": self.client, "protocol": self.protocol}, self.timeout_ms,
                               self._hello_again)
        if self._on_change is not None:
            self._on_change(change)

    def _hello_again(self, result: Any, error: Optional[ApiError]) -> None:
        if error is not None or not isinstance(result, dict):
            return
        self.hello = result
        if result.get("protocol") != self.protocol and self._link is not None:
            # The station came back speaking another protocol (a restart onto another release): refuse it now,
            # as open() would have, rather than let calls fail later in ways that don't say why
            with self._lock:
                self._refused = self._mismatch(result)
            self._link.close()
