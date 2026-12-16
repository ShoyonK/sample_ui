import QtQuick 2.15

RulesPanelForm {
    signal addRequested()
    signal editRequested(int index)
    signal removeRequested(int index)

    addButton.onClicked: addRequested()
}
