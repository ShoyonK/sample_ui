import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import "../../theme"
import "../../components"
import "../../components/selection.js" as Selection

// Click selects; Ctrl+click toggles; Shift+click selects a range (req 9). Right-click: Save selected.
Rectangle {
    id: row
    signal clicked(string mode)
    signal saveRequested()

    objectName: "historyRow_" + index
    width: ListView.view ? ListView.view.width : 600
    height: Math.max(34, Theme.px(34))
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
    }
    AppMenu {
        id: menu
        AppMenuItem {
            text: "Save selected…"
            onTriggered: row.saveRequested()
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: Theme.s3
        anchors.rightMargin: Theme.s3
        spacing: Theme.s2

        Text {
            text: model.time
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontXs
            color: Theme.textMuted
            Layout.minimumWidth: Math.max(64, Theme.px(66))
        }
        // req 9 colors: READ blue, register WRITE green, field WRITE yellow
        Chip {
            text: model.operation
            tone: model.kind === "field_write" ? "warn" : model.kind === "write" ? "ok" : "info"
            Layout.minimumWidth: Math.max(54, Theme.px(54))
        }
        Text {
            text: model.target
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontSm
            color: Theme.textPrimary
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
        Text {
            text: model.valueText
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontSm
            color: Theme.textPrimary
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
