import QtQuick 2.15
import SequenceEditor 1.0

// Header for one condition column: name, temperature, then every override as a
// key/value table. Up to 4 overrides use one table column, 5–8 use two, 9+ use
// three; `span` widens the column to match (see header_grid in backend.py).
Item {
    id: root
    implicitWidth: Math.round(Theme.condCol * span)
    implicitHeight: col.implicitHeight + 2 * pad

    readonly property int pad: 6

    property string name: "50C"
    property string label: ""   // "" = unlabeled: the temperature is the heading
    property string temp: "50 °C"
    property var ovr: DesignData.headerSample.ovr
    property int gridCols: 2
    property real span: 1.8
    property real dividerHeight: height   // full header height when used in the grid
    property bool colSelected: false

    // tint when a cell in this column is selected
    Rectangle {
        visible: root.colSelected
        width: root.width
        height: root.dividerHeight
        color: Theme.selectBg
    }

    // divider on the left edge separates condition columns
    Rectangle {
        width: 1
        height: root.dividerHeight
        color: Theme.divider
    }

    Column {
        id: col
        x: root.pad + 2
        // centred when shorter than the header row, top-aligned when it's the tallest
        y: Math.max(root.pad, (root.dividerHeight - implicitHeight) / 2)
        width: root.width - 2 * root.pad - 2
        spacing: 2

        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: root.label !== "" ? root.label : root.temp
            elide: Text.ElideRight
            font.pixelSize: Theme.fontBody
            font.bold: true
            color: root.colSelected ? Theme.accentText : Theme.textSecondary
        }
        Text {
            visible: root.label !== ""
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: root.temp
            font.pixelSize: Theme.fontTiny
            color: Theme.textMuted
        }

        Grid {
            id: ovrGrid
            width: parent.width
            visible: root.ovr.length > 0
            columns: root.gridCols
            columnSpacing: 10
            rowSpacing: 1

            readonly property real cellWidth: (width - (columns - 1) * columnSpacing) / columns

            Repeater {
                model: root.ovr

                // one "key   value" pair; key left, value right-aligned so columns line up
                Item {
                    width: ovrGrid.cellWidth
                    height: valueText.implicitHeight

                    Text {
                        anchors.left: parent.left
                        anchors.right: valueText.left
                        anchors.rightMargin: 4
                        text: modelData.key
                        elide: Text.ElideRight
                        font.pixelSize: Theme.fontTiny
                        color: Theme.textMuted
                    }
                    Text {
                        id: valueText
                        anchors.right: parent.right
                        text: modelData.value
                        font.pixelSize: Theme.fontTiny
                        font.family: Theme.mono
                        color: Theme.warnText
                    }
                }
            }
        }
    }
}
