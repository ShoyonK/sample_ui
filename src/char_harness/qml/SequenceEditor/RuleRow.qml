import QtQuick 2.15

RuleRowForm {
    rowArea.onClicked: if (panel) panel.editRequested(ruleIndex)
    editArea.onClicked: if (panel) panel.editRequested(ruleIndex)
    removeArea.onClicked: if (panel) panel.removeRequested(ruleIndex)
}
