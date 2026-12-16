import QtQuick 2.15

CellSettingsPanelForm {
    // scope: "cells" = the selected cell(s); "row" = the selected test(s) at every condition
    signal propertyEdited(string name, string text, string scope)
    signal propertyResetRequested(string name, string scope)
    signal clearRequested()

    readonly property string scope: scopeCombo.currentIndex === 1 ? "row" : "cells"

    // called by PropertyRow delegates
    function editProperty(name, text) { propertyEdited(name, text, scope) }
    function resetProperty(name) { propertyResetRequested(name, scope) }

    onCellPanelChanged: if (cellPanel.empty) scopeCombo.currentIndex = 0
    clearButton.onClicked: clearRequested()
}
