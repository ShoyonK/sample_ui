"""Page objects: tests talk in user terms ("open register", "click Write"); clicking details live here.

Elements are found by objectName, never by position, so layout changes in Design Studio don't break tests.
"""

from __future__ import annotations

from PyQt5.QtCore import QEvent, QObject, QPointF, Qt
from PyQt5.QtGui import QGuiApplication, QKeyEvent
from PyQt5.QtQuick import QQuickItem
from PyQt5.QtTest import QTest

# Fixed waits, for when there's no condition to wait_for: letting a frame's bindings and layout run, giving a
# menu or another window its moment, and watching for something that must NOT happen. Everything else waits
# for a condition (Ui.wait_for), which is faster and doesn't flake on a slow machine.
FRAME_MS = 30            # a click's handlers, bindings and layout
MENU_OPEN_MS = 300       # a click in the instant a menu opens can be dropped; no person is that fast
OTHER_WINDOW_MS = 150    # a pop-out renders on its own, after the main window
STAYS_PUT_MS = 100       # long enough for something that shouldn't happen to have happened
SCROLL_MS = 100          # a Flickable's new position reaches its delegates
THEME_SWITCH_MS = 200    # a light/dark switch re-evaluates every colour binding
FIRST_FRAME_MS = 50      # a newly shown window's first frames
CHAOS_STEP_MS = 10       # the real-window chaos run: enough for QML to react, short enough for 150 steps a seed
WAIT_MS = 2000           # wait_for's default timeout


def popout(key: str):
    """The visible pop-out window for `key` ("page:dumps", "logger", "tool:rfSwitch"...), or None."""
    return next((w for w in QGuiApplication.topLevelWindows()
                 if w.objectName() == f"popout_{key}" and w.isVisible()), None)


def in_window(window, name: str):
    """The item named `name` in `window`'s visual tree, or None."""
    stack = [window.contentItem()]
    while stack:
        item = stack.pop()
        if item.objectName() == name:
            return item
        stack.extend(item.childItems())
    return None


def in_popout(key: str, name: str):
    """The item named `name` in the pop-out for `key`, or None (also while the pop-out isn't open)."""
    window = popout(key)
    return in_window(window, name) if window is not None else None


def console_text(vm) -> str:
    """A console-style ViewModel's output (the Python console, custom functions, the DUT control explorer)."""
    return "\n".join(r["text"] for r in vm.output.items)


class Ui:
    def __init__(self, app, qtbot) -> None:
        self.app = app
        self.window = app.window
        self.qtbot = qtbot

    # ---- primitives ---------------------------------------------------------------------------

    def lookup(self, name: str):
        """QObject children (popups) and the visual tree (list delegates have no QObject parent).

        The same panel can exist twice (e.g. the log in the dock and in its pop-out window), so a
        visible match wins over a hidden one.
        """
        matches = list(self.window.findChildren(QObject, name))
        stack = [self.window.contentItem()]
        while stack:
            item = stack.pop()
            if item.objectName() == name and item not in matches:
                matches.append(item)
            # Popups (tooltips, menus) aren't items; when a Repeater made their owner, they're only reachable
            # as that item's direct QObject children.
            for child in item.findChildren(QObject, name, Qt.FindDirectChildrenOnly):
                if child not in matches:
                    matches.append(child)
            stack.extend(item.childItems())
        # Items in a hidden window still report visible=true, so also require the item's own window.
        def on_screen(obj) -> bool:
            in_main = not isinstance(obj, QQuickItem) or obj.window() is self.window
            return in_main and bool(obj.property("visible"))

        visible = [m for m in matches if on_screen(m)]
        return (visible or matches or [None])[0]

    def find(self, name: str) -> QQuickItem:
        item = self.lookup(name)
        assert item is not None, f"no element named {name!r}"
        return item

    def exists(self, name: str) -> bool:
        return self.lookup(name) is not None

    def visible(self, name: str) -> bool:
        item = self.lookup(name)
        return bool(item and item.property("visible"))

    def settle(self, ms: int = FRAME_MS) -> None:
        self.qtbot.wait(ms)

    def click(self, name: str, double: bool = False) -> None:
        item = self.find(name)
        assert item.property("visible") and item.property("enabled"), f"{name} isn't clickable"
        center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
        if double:
            QTest.mouseDClick(self.window, Qt.LeftButton, Qt.NoModifier, center)
        else:
            QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, center)
        self.settle()

    def right_click(self, name: str) -> None:
        self.click_item(self.find(name), Qt.RightButton)

    def click_item(self, item: QQuickItem, button=Qt.LeftButton, modifiers=Qt.NoModifier, double: bool = False,
                   window=None) -> None:
        """Clicks the middle of `item`, with any modifiers; `window` when it's in a pop-out."""
        window = window or self.window
        center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
        if double:
            QTest.mouseDClick(window, button, modifiers, center)
        else:
            QTest.mouseClick(window, button, modifiers, center)
        self.settle(FRAME_MS if window is self.window else OTHER_WINDOW_MS)

    def open_menu(self, trigger: str, menu: str) -> None:
        """Right-clicks `trigger` and waits until `menu` is open and ready for a click."""
        self.right_click(trigger)
        self.wait_for(lambda: self.find(menu).property("opened"))
        self.settle(MENU_OPEN_MS)

    def activate(self, key: str):
        """Brings the pop-out for `key` to the front and returns its window, once it's active."""
        window = popout(key)
        assert window is not None, f"no pop-out {key!r}"
        window.requestActivate()
        self.qtbot.waitUntil(window.isActive, timeout=WAIT_MS)
        return window

    def wait_for_popout(self, key: str, name: str):
        """Waits until the pop-out for `key` is open and shows `name`; returns its window."""
        self.wait_for(lambda: in_popout(key, name) is not None)
        return popout(key)

    def show_page(self, page: str) -> None:
        """Navigates without clicking (any page, even one without a nav tab) and waits until it has loaded."""
        self.app.container.shell.navigate(page)
        self.wait_for(lambda: self.find(f"page_{page}").property("item") is not None)
        self.settle()

    def type_text(self, name: str, text: str, enter: bool = True) -> None:
        field = self.find(name)
        field.forceActiveFocus()
        field.setProperty("text", "")
        for char in text:
            self._key(0, char)
        if enter:
            self._key(Qt.Key_Return, "\r")
        self.settle()

    def _key(self, key: int, text: str) -> None:
        for kind in (QEvent.KeyPress, QEvent.KeyRelease):
            QGuiApplication.sendEvent(self.window, QKeyEvent(kind, key, Qt.NoModifier, text))

    def text(self, name: str) -> str:
        return str(self.find(name).property("text"))

    def enabled(self, name: str) -> bool:
        return bool(self.find(name).property("enabled"))

    def wait_for(self, predicate, timeout: int = WAIT_MS) -> None:
        self.qtbot.waitUntil(predicate, timeout=timeout)

    def navigate(self, page: str) -> None:
        self.click(f"nav_{page}")


class RegistersPage(Ui):
    def search(self, text: str) -> None:
        self.type_text("treeSearchField", text)

    def open_register(self, full_name: str) -> None:
        peripheral = full_name.split(".")[0]
        self.wait_for(lambda: self.exists(f"treeRow_{peripheral}"))
        if not self.exists(f"treeRow_{full_name}"):
            self.click(f"treeRow_{peripheral}")
            self.wait_for(lambda: self.exists(f"treeRow_{full_name}"))
        self.click(f"treeRow_{full_name}")
        self.wait_for(lambda: self.text("detailTitle") == full_name)

    def value_text(self) -> str:
        return self.text("registerValueField")

    def write(self, value: str) -> None:
        self.type_text("registerValueField", value, enter=False)
        self.click("writeButton")

    def toggle_bit(self, bit: int) -> None:
        self.click(f"bit_{bit}")


class Dialogs(Ui):
    def confirm_open(self) -> bool:
        return self.visible("confirmDialog")

    def cancel_confirm(self) -> None:
        self.click("confirmCancelButton")

    def accept_confirm(self) -> None:
        self.click("confirmAcceptButton")

    def alert_open(self) -> bool:
        return self.visible("alertDialog")

    def recovery_open(self) -> bool:
        return self.visible("disconnectDialog")
