import QtQuick 2.15

CoverageRowForm {
    removeArea.onClicked: if (panel) panel.removeTestRequested(testName)
}
