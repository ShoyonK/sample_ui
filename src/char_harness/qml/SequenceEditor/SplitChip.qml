import QtQuick 2.15

SplitChipForm {
    mouseArea.onClicked: if (panel) panel.splitToggled(testName, letter)
}
