import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0

Rectangle {
    id: root
    implicitHeight: Math.max(26, Theme.px(26))
    color: Theme.surface

    property alias messageLabel: messageLabel
    property alias stationLabel: stationLabel
    property alias zoomLabel: zoomLabel

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: 1
        color: Theme.border
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 14
        anchors.rightMargin: 14
        spacing: 14

        Text {
            id: messageLabel
            objectName: "statusMessage"
            text: "Session open"
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontXs
            color: Theme.textMuted
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
        Text {
            id: stationLabel
            objectName: "statusStation"
            text: "LAB-FAKE-01 · release 2.4.1 · protocol 3"
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontXs
            color: Theme.textMuted
        }
        Text {
            id: zoomLabel
            objectName: "statusZoom"
            text: "100%"
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontXs
            color: Theme.textMuted
        }
    }
}
