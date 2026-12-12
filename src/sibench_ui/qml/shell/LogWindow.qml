import QtQuick 2.15
import QtQuick.Window 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0
import "../dialogs"
import "../pages/dock"

// Req 35 pop-out: the log in its own window, synced with the dock panel.
Window {
    id: logWindow
    objectName: "logWindow"
    title: "SiBench — Log"
    width: 900
    height: 600
    color: Theme.canvas
    visible: app.log.poppedOut
    onClosing: app.log.setPoppedOut(false)

    OverlayTracker { }

    LogPanel {
        anchors.fill: parent
        anchors.margins: 10
        inWindow: true
    }

    ToastStack {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: 20
        anchors.bottomMargin: 20
    }
}
