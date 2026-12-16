import QtQuick 2.15
import SequenceEditor 1.0

// One test × condition cell.
//  * the checkbox (mouseArea) toggles whether the test runs here
//  * anywhere else in the cell (cellArea) selects it, to edit its settings
//  * a dot in the corner means the cell has its own settings
// Check-mark variants are QML states, so they show in Design Studio's States view.
Item {
    id: root
    implicitWidth: Math.round(Theme.condCol * span)
    implicitHeight: Theme.rowHeight

    property var panel: null
    property string testName: "rx_sens"
    property string cond: "rt"
    property string cellState: "rule"   // "rule" | "on" | "off" | ""
    property real span: 1               // matches the header column width
    property bool selected: false
    property bool custom: false         // has per-cell settings
    property alias mouseArea: mouseArea
    property alias cellArea: cellArea

    state: cellState === "" ? "none" : cellState

    // selection / hover highlight behind the checkbox
    Rectangle {
        anchors.fill: parent
        anchors.margins: 3
        radius: 6
        color: root.selected ? Theme.selectBg : (cellArea.containsMouse ? Theme.headerRow : "transparent")
        border.color: root.selected ? Theme.selectBorder : "transparent"
        border.width: root.selected ? 1.5 : 0
    }

    MouseArea {
        id: cellArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
    }

    Rectangle {
        id: box
        anchors.centerIn: parent
        width: 22
        height: 22
        radius: 5
        color: Theme.surface
        border.color: Theme.border

        Text {
            id: mark
            anchors.centerIn: parent
            text: ""
            font.pixelSize: Theme.fontEmph
            color: Theme.accentText
        }

        MouseArea {
            id: mouseArea
            anchors.fill: parent
            anchors.margins: -4
            cursorShape: Qt.PointingHandCursor
        }
    }

    // custom-settings marker, on the checkbox's top-right corner so it's clearly this cell's
    Rectangle {
        visible: root.custom
        x: box.x + box.width - width / 2
        y: box.y - height / 2
        width: 8
        height: width
        radius: width / 2
        color: Theme.customDot
        border.color: Theme.surface
        border.width: 1.5
    }

    states: [
        State {
            name: "none"
        },
        State {
            name: "rule"
            PropertyChanges { target: box; color: Theme.accentBg; border.color: Theme.accentBorder }
            PropertyChanges { target: mark; text: "✓"; color: Theme.accentText }
        },
        State {
            name: "on"
            PropertyChanges { target: box; color: Theme.warnBg; border.color: Theme.warnBorder }
            PropertyChanges { target: mark; text: "✓"; color: Theme.warnText }
        },
        State {
            name: "off"
            PropertyChanges { target: box; color: Theme.warnBg; border.color: Theme.warnBorder }
            PropertyChanges { target: mark; text: "✕"; color: Theme.warnText }
        }
    ]
}
