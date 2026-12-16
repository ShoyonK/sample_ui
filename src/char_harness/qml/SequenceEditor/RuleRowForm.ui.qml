import QtQuick 2.15
import QtQuick.Layouts 1.15
import SequenceEditor 1.0

Item {
    id: root
    implicitWidth: 500
    implicitHeight: flow.implicitHeight + 16

    property var panel: null
    property int ruleIndex: 0
    property string match: "tag: rx"
    property var conds: ["all conditions"]
    property string splits: "A–F"

    property alias rowArea: rowArea
    property alias editArea: editArea
    property alias removeArea: removeArea

    Rectangle {
        anchors.fill: parent
        anchors.topMargin: 1
        radius: 6
        color: rowArea.containsMouse || editArea.containsMouse ? Theme.panel : "transparent"
    }

    Rectangle {
        width: parent.width
        height: 1
        color: Theme.divider
    }

    // Whole row is clickable (opens the editor); sits under the buttons.
    MouseArea {
        id: rowArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
    }

    RowLayout {
        anchors.fill: parent
        anchors.topMargin: 8
        anchors.bottomMargin: 8
        anchors.leftMargin: 4
        anchors.rightMargin: 4
        spacing: 10

        Flow {
            id: flow
            Layout.fillWidth: true
            spacing: 6

            Pill { text: root.match }
            Text {
                text: "→"
                height: Theme.pillHeight
                verticalAlignment: Text.AlignVCenter
                font.pixelSize: Theme.fontBody
                color: Theme.textMuted
            }
            Repeater {
                model: root.conds
                Pill {
                    text: modelData
                    color: Theme.condBg
                    fg: Theme.condText
                }
            }
            Pill {
                text: root.splits
                color: Theme.splitBg
                fg: Theme.splitText
                mono: true
            }
        }

        Text {
            text: "✎"
            font.pixelSize: Theme.fontEmph
            color: editArea.containsMouse ? Theme.accentText : Theme.textFaint
            Layout.alignment: Qt.AlignTop
            Layout.topMargin: 2
            MouseArea {
                id: editArea
                anchors.fill: parent
                anchors.margins: -6
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
            }
        }

        Text {
            text: "✕"
            font.pixelSize: Theme.fontBody
            color: removeArea.containsMouse ? Theme.errText : Theme.textFaint
            Layout.alignment: Qt.AlignTop
            Layout.topMargin: 3
            MouseArea {
                id: removeArea
                anchors.fill: parent
                anchors.margins: -6
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
            }
        }
    }
}
