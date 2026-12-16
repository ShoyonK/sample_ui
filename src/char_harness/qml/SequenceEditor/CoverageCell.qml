import QtQuick 2.15

CoverageCellForm {
    mouseArea.onClicked: if (panel) panel.cellToggled(testName, cond)
    cellArea.onClicked: {
        if (!panel) return
        var mode = (mouse.modifiers & Qt.ShiftModifier) ? "range"
                 : (mouse.modifiers & Qt.ControlModifier) ? "toggle" : "replace"
        panel.cellSelected(testName, cond, mode)
    }
}
