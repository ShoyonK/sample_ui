import QtQuick 2.15
import SequenceEditor 1.0

Rectangle {
    id: root
    property alias text: label.text
    property color fg: Theme.accentText
    property bool mono: false

    color: Theme.accentBg
    radius: Theme.radiusSmall
    implicitWidth: label.implicitWidth + 16
    implicitHeight: Theme.pillHeight

    Text {
        id: label
        text: "pill"
        anchors.centerIn: parent
        color: root.fg
        font.pixelSize: Theme.fontBody
        font.family: root.mono ? Theme.mono : Qt.application.font.family
    }
}
