import QtQuick 2.15
import SequenceEditor 1.0

Rectangle {
    id: root
    implicitWidth: Math.round(18 * Theme.fontScale)
    implicitHeight: Math.round(20 * Theme.fontScale)
    radius: 4

    property var panel: null
    property string testName: "rx_sens"
    property string letter: "A"
    property bool active: true
    property alias mouseArea: mouseArea

    color: active ? Theme.splitBg : Theme.surface
    border.color: active ? Theme.splitBorder : Theme.divider

    Text {
        anchors.centerIn: parent
        text: root.letter
        font.family: Theme.mono
        font.pixelSize: Theme.fontSmall
        color: root.active ? Theme.splitText : Theme.textFaint
    }

    MouseArea {
        id: mouseArea
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
    }
}
