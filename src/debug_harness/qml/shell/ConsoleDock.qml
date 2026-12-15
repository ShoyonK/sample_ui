import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// Test output and the harness's messages for this window's activities (H-UI-4). Closed, it's a strip at the bottom
// of the window, so the pages have the room; a click on the strip opens or closes it. The strip is the console's
// heading: its name, how many lines, and Clear while it's open.
ColumnLayout {
    id: dock
    property real panelHeight: 170
    spacing: 0

    AbstractButton {
        id: toggle
        objectName: "consoleToggle"
        Layout.fillWidth: true
        implicitHeight: Math.max(28, Theme.px(28))
        hoverEnabled: true
        Accessible.name: app.console.open ? "Hide the console" : "Show the console"
        onClicked: app.console.toggle()

        background: Rectangle {
            color: toggle.hovered ? Theme.surface2 : Theme.surface
            border.width: toggle.visualFocus ? 2 : 0
            border.color: Theme.focusRing
            Rectangle {
                width: parent.width
                height: 1
                color: Theme.border
            }
        }
        contentItem: RowLayout {
            spacing: Theme.s2
            Item {
                Layout.preferredWidth: Theme.s4 - Theme.s2
            }
            Icon {
                name: app.console.open ? "chevronDown" : "chevronRight"
                size: 11
            }
            Text {
                text: "Console"
                font.family: Theme.fontUi
                font.pixelSize: Theme.fontSm
                font.weight: Font.DemiBold
                color: Theme.textPrimary
            }
            Text {
                objectName: "consoleCount"
                Layout.fillWidth: true
                text: (app.console.model.count === 1 ? "1 line" : app.console.model.count + " lines")
                      + (app.console.droppedText !== "" ? " · " + app.console.droppedText : "")
                wrapMode: Text.Wrap
                font.family: Theme.fontUi
                font.pixelSize: Theme.fontXs
                color: Theme.textMuted
            }
            AppButton {
                objectName: "consoleClearButton"
                Layout.rightMargin: Theme.s3     // in line with the console's edge
                visible: app.console.open
                enabled: app.console.model.count > 0
                text: "Clear"
                iconName: "erase"
                small: true
                onClicked: app.console.clear()
            }
        }
    }
    Item {
        Layout.fillWidth: true
        Layout.preferredHeight: dock.panelHeight
        visible: app.console.open

        ConsolePanel {
            objectName: "console"
            anchors.fill: parent
            anchors.margins: Theme.s3
            anchors.topMargin: 0
            title: "Console"
            headed: false
            model: app.console.model
        }
    }
}
