import QtQuick 2.15

ConditionsPanelForm {
    signal conditionSelected(string name)
    signal addRequested()
    signal editRequested(string name)
    signal removeRequested(string name)
    signal ungroupRequested(string name)

    addButton.onClicked: addRequested()
    editButton.onClicked: editRequested(selectedCondition)
    removeButton.onClicked: removeRequested(selectedCondition)
    ungroupButton.onClicked: ungroupRequested(selectedCondition)
}
