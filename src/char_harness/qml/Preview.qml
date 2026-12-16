import QtQuick 2.15
import QtQuick.Controls 2.15
import SequenceEditor 1.0

// Design-time entry point (mainFile in SequenceEditor.qmlproject).
// Shows MainScreen with DesignData; no Python backend needed.
ApplicationWindow {
    width: 1600
    height: 1000
    visible: true
    title: "Sequence Editor — design preview"
    font.pixelSize: Theme.fontBody

    MainScreen {
        anchors.fill: parent
    }
}
