import QtQuick 2.15
import SequenceEditor 1.0

// One condition. Overrides are chips that wrap onto as many lines as they
// need, and the card grows to fit them, so nothing spills past the border.
Rectangle {
    id: root
    implicitWidth: 250
    implicitHeight: col.implicitHeight + 2 * pad
    radius: 8

    readonly property int pad: 8

    property var panel: null
    property string name: "hot_low_io"
    property string label: "hot_low_io"   // "" = unlabeled: shown by temperature only
    property string temp: "85 °C"
    property var overrides: ["IO 3 V"]
    property bool selected: false
    property bool isSweep: false   // one card for a whole temperature sweep
    property alias mouseArea: mouseArea

    color: selected ? Theme.selectBg : Theme.surface
    border.color: selected ? Theme.selectBorder : Theme.border
    border.width: selected ? 1.5 : 1

    Column {
        id: col
        x: root.pad
        y: root.pad
        width: root.width - 2 * root.pad
        spacing: 4

        Row {
            width: parent.width
            spacing: 6

            Text {
                width: Math.min(implicitWidth, parent.width - (root.isSweep ? sweepBadge.width + 6 : 0))
                text: root.label !== "" ? root.label : root.temp
                elide: Text.ElideRight
                font.family: root.label !== "" && !root.isSweep ? Theme.mono : Qt.application.font.family
                font.pixelSize: Theme.fontBody
                font.bold: true
                color: Theme.text
            }
            Pill {
                id: sweepBadge
                visible: root.isSweep
                text: "≋ sweep"
                implicitHeight: Math.round(18 * Theme.fontScale)
                color: Theme.accentBg
                fg: Theme.accentText
            }
        }
        Text {
            width: parent.width
            text: root.isSweep ? root.temp   // range · step · count; overrides are the chips
                  : (root.label !== "" ? root.temp + " · " : "")
                  + (root.overrides.length === 0 ? "nominal"
                     : root.overrides.length + (root.overrides.length === 1 ? " override" : " overrides"))
            elide: Text.ElideRight
            font.pixelSize: Theme.fontBody
            color: Theme.textSecondary
        }
        Flow {
            width: parent.width
            visible: root.overrides.length > 0
            spacing: 4

            Repeater {
                model: root.overrides
                Pill {
                    text: modelData
                    color: Theme.warnBg
                    fg: Theme.warnText
                    implicitHeight: Math.round(20 * Theme.fontScale)
                }
            }
        }
    }

    MouseArea {
        id: mouseArea
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
    }
}
