"""Startup timing, so slow launches can be measured on the machine where they happen.

A single-file PyInstaller exe runs as two processes: a small bootloader that unpacks
everything to a temp folder, then the real Python process. The bootloader's start time is
the moment the user launched the exe, so:

    unpack = python process start - bootloader start
    load   = first frame drawn    - python process start   (Python, imports, Qt, QML)

Everything here is best-effort: if a time can't be read it's left out, never raised.
"""
from __future__ import annotations

import os
import sys
import time


def _process_start_windows(pid: int) -> float | None:
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.windll.kernel32
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return None
    try:
        ft = [wintypes.FILETIME() for _ in range(4)]
        if not k32.GetProcessTimes(h, *[ctypes.byref(f) for f in ft]):
            return None
        created = (ft[0].dwHighDateTime << 32) | ft[0].dwLowDateTime   # 100 ns since 1601
        return created / 1e7 - 11644473600.0
    finally:
        k32.CloseHandle(h)


def _process_start_linux(pid: int) -> float | None:
    with open(f"/proc/{pid}/stat") as f:
        start_ticks = int(f.read().rsplit(")", 1)[1].split()[19])
    # /proc/stat's boot time is rounded to whole seconds, so go via uptime (1/100 s) instead.
    with open("/proc/uptime") as f:
        uptime = float(f.read().split()[0])
    return time.time() - uptime + start_ticks / os.sysconf("SC_CLK_TCK")


def process_start(pid: int) -> float | None:
    try:
        if sys.platform == "win32":
            return _process_start_windows(pid)
        if sys.platform.startswith("linux"):
            return _process_start_linux(pid)
    except Exception:  # noqa: BLE001 - timing must never break startup
        return None
    return None


class StartupTimer:
    def __init__(self) -> None:
        self.python_start = process_start(os.getpid()) or time.time()
        self.launch = self.python_start
        # Single-file build: the parent is the unpacking bootloader, started moments earlier.
        if getattr(sys, "frozen", False):
            parent = process_start(os.getppid())
            if parent is not None and 0 <= self.python_start - parent < 300:
                self.launch = parent
        self.first_frame: float | None = None
        self.marks: list[tuple[str, float]] = [("python started", self.python_start), ("python init", time.time())]

    def mark(self, name: str) -> None:
        self.marks.append((name, time.time()))

    def detail(self) -> str:
        """Time spent in each step, e.g. 'imports 0.4 s · QApplication 0.1 s · …'."""
        parts, prev = [], self.marks[0][1]
        for name, t in self.marks[1:]:
            parts.append(f"{name} {t - prev:.2f}s")
            prev = t
        return " · ".join(parts)

    def mark_first_frame(self) -> None:
        if self.first_frame is None:
            self.first_frame = time.time()
            self.mark("first frame")

    @property
    def unpack(self) -> float:
        return max(self.python_start - self.launch, 0.0)

    @property
    def load(self) -> float:
        return max((self.first_frame or time.time()) - self.python_start, 0.0)

    @property
    def total(self) -> float:
        return self.unpack + self.load

    def summary(self) -> str:
        if self.unpack >= 0.05:
            return f"Started in {self.total:.1f} s (unpack {self.unpack:.1f} s · load {self.load:.1f} s)"
        return f"Started in {self.total:.1f} s"
