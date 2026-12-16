import QtQuick 2.15

ConditionCardForm {
    mouseArea.onClicked: if (panel) panel.conditionSelected(name)
    mouseArea.onDoubleClicked: if (panel) panel.editRequested(name)
}
