"""Starting SiBench from the harness (H-EXT-1): a separate program, not waited for.

The harness reaches SiBench only by its command line, never by importing it. Today the harness runs on its
in-memory station, which another program can't reach, so SiBench starts on its own demo station at the same
position; once the harness talks to a station service, SiBench is pointed at that station's address.
"""

from __future__ import annotations

import subprocess
import sys
from typing import List


def sibench_command(position: int) -> List[str]:
    return [sys.executable, "-m", "sibench_ui", "--backend", "fake", "--position", str(position)]


def launch_sibench(position: int) -> int:
    """Starts SiBench on `position` and returns its process id; raises OSError if it can't start."""
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    process = subprocess.Popen(sibench_command(position), creationflags=flags, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    return process.pid
