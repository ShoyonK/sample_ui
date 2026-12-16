import QtQuick 2.15
import SequenceEditor 1.0

// One test row. The ✕ / name / tag block is frozen: it sits on top at
// x = frozenX (the grid's horizontal scroll), so it stays put while the
// condition cells scroll underneath.
Item {
    id: root
    implicitWidth: scrollRow.implicitWidth
    // a long instance name wraps, and its row grows to fit it
    implicitHeight: Math.max(Theme.rowHeight, nameText.implicitHeight + 12)

    readonly property int frozenWidth: Theme.removeCol + Theme.nameCol + Theme.tagCol

    property var panel: null
    property real frozenX: 0
    property string testName: "rx_sens"
    property string tag: "rx"
    property var cells: DesignData.coverage[0].cells
    property var splits: DesignData.coverage[0].splits
    property bool rowSelected: false
    property alias removeArea: removeArea

    Rectangle {
        anchors.bottom: parent.bottom
        width: parent.width
        height: 1
        color: Theme.divider
    }

    // ---- scrolling part
    Row {
        id: scrollRow
        anchors.fill: parent

        Item { width: root.frozenWidth; height: 1 }

        Repeater {
            model: root.cells
            CoverageCell {
                height: scrollRow.height
                panel: root.panel
                testName: root.testName
                cond: modelData.cond
                cellState: modelData.state
                span: modelData.span
                selected: modelData.selected
                custom: modelData.custom
            }
        }

        Item {
            width: Theme.splitsCol
            height: parent.height
            Row {
                anchors.centerIn: parent
                spacing: 3
                Repeater {
                    model: root.splits
                    SplitChip {
                        panel: root.panel
                        testName: root.testName
                        letter: modelData.letter
                        active: modelData.active
                    }
                }
            }
        }
    }

    // ---- frozen part
    Rectangle {
        x: root.frozenX
        z: 1
        width: root.frozenWidth
        height: parent.height
        color: Theme.surface

        Rectangle {
            anchors.bottom: parent.bottom
            width: parent.width
            height: 1
            color: Theme.divider
        }
        Rectangle {
            visible: root.frozenX > 0
            anchors.right: parent.right
            width: 1
            height: parent.height
            color: Theme.border
        }

        Row {
            anchors.fill: parent

            Item {
                width: Theme.removeCol
                height: parent.height
                Text {
                    anchors.centerIn: parent
                    text: "✕"
                    font.pixelSize: Theme.fontSmall
                    color: removeArea.containsMouse ? Theme.errText : Theme.textFaint
                }
                MouseArea {
                    id: removeArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                }
            }
            Text {
                id: nameText
                width: Theme.nameCol
                height: parent.height
                verticalAlignment: Text.AlignVCenter
                text: root.testName
                wrapMode: Text.WrapAnywhere
                font.family: Theme.mono
                font.pixelSize: Theme.fontBody
                font.bold: root.rowSelected
                color: root.rowSelected ? Theme.accentText : Theme.text
            }
            Text {
                width: Theme.tagCol
                height: parent.height
                verticalAlignment: Text.AlignVCenter
                text: root.tag
                font.pixelSize: Theme.fontSmall
                color: Theme.textMuted
            }
        }
    }
}
