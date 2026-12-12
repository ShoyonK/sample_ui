"""Page objects: tests talk in user terms ("open register", "click Write"); clicking details live here.

Elements are found by objectName, never by position, so layout changes in Design Studio don't break tests.
"""

from __future__ import annotations

# The window driver is shared with the Debug Harness's tests; tests import these names from here.
from qml_driver import (CHAOS_STEP_MS, FIRST_FRAME_MS, FRAME_MS, MENU_OPEN_MS, OTHER_WINDOW_MS,  # noqa: F401
                        SCROLL_MS, STAYS_PUT_MS, THEME_SWITCH_MS, WAIT_MS, Ui, console_text, in_popout, in_window,
                        popout)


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
