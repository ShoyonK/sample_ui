import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// Req 21 results table header: click a column to sort by it, click again to reverse.
Rectangle {
    id: root
    property string sortColumn: ""
    property bool descending: false
    signal sortRequested(string column)

    // Column widths, shared with RadioRow; Status takes the rest.
    readonly property var widths: ({ peripheral: 120, register: 160, field: 170, expected: 200, actual: 220 })
    readonly property var columns: [
        { key: "peripheral", title: "Peripheral", width: widths.peripheral },
        { key: "register", title: "Register", width: widths.register },
        { key: "field", title: "Field", width: widths.field },
        { key: "expected", title: "Expected", width: widths.expected },
        { key: "actual", title: "Actual", width: widths.actual },
        { key: "status", title: "Status", width: -1 }
    ]

    implicitHeight: 30
    color: Theme.surface2

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: Theme.s3
        anchors.rightMargin: Theme.s3
        spacing: Theme.s3
        Repeater {
            model: root.columns
            delegate: Item {
                objectName: "radioSort_" + modelData.key
                Layout.preferredWidth: modelData.width > 0 ? modelData.width : -1
                Layout.fillWidth: modelData.width < 0
                Layout.fillHeight: true
                HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: root.sortRequested(modelData.key) }
                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: Theme.s1
                    Text {
                        text: modelData.title
                        font.pixelSize: Theme.fontXs
                        font.weight: Font.DemiBold
                        color: hover.hovered || root.sortColumn === modelData.key ? Theme.textPrimary : Theme.textMuted
                    }
                    Icon {
                        visible: root.sortColumn === modelData.key
                        name: root.descending ? "down" : "up"
                        size: 10
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }
            }
        }
    }
}
