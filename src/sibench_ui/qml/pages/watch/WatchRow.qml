import QtQuick 2.15
import QtQuick.Controls 2.15
import "../../theme"
import "../../components"
import "../../components/selection.js" as Selection

// Click selects; Ctrl+click toggles; Shift+click selects a range. Double-click writes a value (req 18).
Rectangle {
    id: row
    signal removeRequested()
    signal clicked(string mode)
    signal writeRequested()
    signal loggerRequested()
    property bool large: false   // bench density: values big enough to read from a step back
    readonly property int valueSize: large ? Theme.fontXl : Theme.fontSm
    property var columnWidths    // pixel widths computed by WatchListPanelForm and shared with its header
    property real rowWidth: 1100

    objectName: "watchRow_" + model.name
    width: rowWidth
    height: large ? Math.max(64, Theme.px(64)) : Math.max(38, Theme.px(38))
    color: Theme.rowColor(model.selected, area.containsMouse)

    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: {
            if (mouse.button === Qt.RightButton) {
                if (!model.selected)
                    row.clicked("single")
                menu.popup()
                return
            }
            row.clicked(Selection.mode(mouse.modifiers))
        }
        onDoubleClicked: if (mouse.button === Qt.LeftButton) row.writeRequested()
    }
    AppMenu {
        id: menu
        AppMenuItem { text: "Write value…"; enabled: model.writable; onTriggered: row.writeRequested() }
        AppMenuItem { text: "Add to logger"; enabled: model.available; onTriggered: row.loggerRequested() }
    }

    Row {
        x: Theme.s3
        height: parent.height

        Text {
            width: row.columnWidths.name; height: parent.height
            rightPadding: 6
            text: model.name
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
            // a saved name this DUT's chip lacks: dimmed, kept for a board that has it
            font.family: Theme.fontMono; font.pixelSize: row.large ? Theme.fontMd : Theme.fontSm
            color: model.available ? Theme.textPrimary : Theme.textMuted
        }
        Rectangle {
            width: row.columnWidths.value; height: parent.height
            color: model.changed ? Theme.changed : "transparent"
            Text {
                anchors.fill: parent
                anchors.leftMargin: 6
                anchors.rightMargin: 6
                text: model.valueText
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
                font.family: model.available ? Theme.fontMono : Theme.fontUi
                font.pixelSize: model.available ? row.valueSize : Theme.fontSm
                font.italic: !model.available
                color: model.available ? Theme.textPrimary : Theme.textMuted
                font.weight: row.large && model.available ? Font.DemiBold : Font.Normal
            }
        }
        Text {
            width: row.columnWidths.enumName; height: parent.height
            leftPadding: 6
            rightPadding: 6
            text: model.enumName || "—"
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
            font.family: Theme.fontMono; font.pixelSize: Theme.fontSm
            color: model.enumName ? Theme.okFg : Theme.borderStrong
        }
        Text {
            width: row.columnWidths.calc; height: parent.height
            rightPadding: 6
            text: model.calcText || "—"
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
            font.family: Theme.fontMono; font.pixelSize: row.valueSize
            font.weight: row.large ? Font.DemiBold : Font.Normal
            color: model.calcText ? Theme.infoFg : Theme.borderStrong
        }
        Text {
            width: row.columnWidths.changed; height: parent.height
            rightPadding: 6
            text: model.changedText
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
            font.pixelSize: Theme.fontSm; color: Theme.textMuted
        }
        Item {
            width: row.columnWidths.trend; height: parent.height
            Sparkline {
                anchors.verticalCenter: parent.verticalCenter
                width: Math.min(parent.width - 12, 110)
                height: row.large ? 34 : 20
                points: model.trend
                lineColor: Theme.textMuted
                lineWidth: 1.2
            }
        }
        IconButton {
            anchors.verticalCenter: parent.verticalCenter
            objectName: "watchRemove_" + model.name
            iconName: "close"
            tip: "Remove"
            onClicked: row.removeRequested()
        }
    }

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 1
        color: Theme.border
    }
}
