"""Running a client's posted callbacks on the test's thread, for tests that talk to a station over TCP.

The GUI posts the client's callbacks to its event loop; these tests post them to a queue and run them here.
(tests/contract doesn't need it: it uses station_client.sync.SyncClient, which runs them on a thread of its own.)
"""

from __future__ import annotations

import queue
import time
from typing import Any, Callable


def pump(posted: "queue.Queue[Callable[[], None]]", until: Callable[[], Any], timeout: float = 5.0) -> None:
    """Runs posted callbacks until `until()` is true. Raises AssertionError after `timeout` seconds."""
    end = time.monotonic() + timeout
    while not until():
        if time.monotonic() > end:
            raise AssertionError("timed out waiting")
        try:
            posted.get(timeout=0.02)()
        except queue.Empty:
            pass
