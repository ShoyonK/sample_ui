import QtQuick 2.15
import QtQuick.Window 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// The Sequences page's XML in its own window, so it can be as big as it needs; closing it brings it back.
Window {
    id: xmlWindow
    objectName: "sequenceXmlWindow"
    title: "Debug Harness — " + (app.sequences.selectedInstance !== "" ? app.sequences.selectedInstance : "XML")
    width: 900
    height: 700
    minimumWidth: 420
    minimumHeight: 300
    color: Theme.canvas
    visible: app.sequences.xmlPoppedOut
    onClosing: app.sequences.dockXml()

    OverlayTracker { }

    Card {
        anchors.fill: parent
        anchors.margins: 10
        SequenceXml {
            anchors.fill: parent
            inWindow: true
        }
    }
}
