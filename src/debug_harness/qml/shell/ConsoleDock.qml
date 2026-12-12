import QtQuick 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// Test output and the harness's messages for this window's activities (H-UI-4).
Item {
    ConsolePanel {
        objectName: "console"
        anchors.fill: parent
        anchors.margins: Theme.s3
        anchors.topMargin: 0
        title: app.console.droppedText !== "" ? "Console · " + app.console.droppedText : "Console"
        model: app.console.model
        onClearRequested: app.console.clear()
    }
}
