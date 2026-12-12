"""Windows-only touches for the frameless main window (Main.qml draws its own title bar)."""

from __future__ import annotations

import sys

from PyQt5.QtGui import QGuiApplication, QWindow

_GWL_STYLE = -16
_WS_MAXIMIZEBOX = 0x00010000
_WS_MINIMIZEBOX = 0x00020000


def keep_taskbar_window_controls(window: QWindow) -> None:
    """A frameless Qt window has no minimise or maximise box, so Windows ignores a click on its taskbar button
    and Win+Down/Win+Up. Adding the two style bits back restores those without drawing any frame."""
    if sys.platform != "win32" or QGuiApplication.platformName() != "windows":
        return
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
    user32.GetWindowLongW.restype = wintypes.LONG
    user32.SetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.LONG)
    user32.SetWindowLongW.restype = wintypes.LONG
    hwnd = wintypes.HWND(int(window.winId()))
    style = user32.GetWindowLongW(hwnd, _GWL_STYLE)
    user32.SetWindowLongW(hwnd, _GWL_STYLE, style | _WS_MINIMIZEBOX | _WS_MAXIMIZEBOX)
