import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

Rectangle {
    id: root
    implicitHeight: Math.max(48, Theme.px(48))
    color: Theme.surface

    property alias chipChip: chipChip
    property alias positionControl: positionControl
    property alias connectionPill: connectionPill
    property alias recoverButton: recoverButton
    property alias phyChip: phyChip
    property alias searchButton: searchButton
    property alias connectionButton: connectionButton
    property alias themeButton: themeButton

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 14
        anchors.rightMargin: 14
        spacing: Theme.s3

        // a fixed slot, so switching to a DUT with a shorter (or no) chip name doesn't shift the DUT buttons
        Item {
            Layout.preferredWidth: Math.max(170, Theme.px(170))
            Layout.preferredHeight: chipChip.implicitHeight

            Chip {
                id: chipChip
                objectName: "chipLabel"
                text: "EFR32XG29XFULL · revA0"
                mono: true
                width: Math.min(implicitWidth, parent.width)   // a longer name elides
            }
        }
        Text {
            text: "DUT"
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontSm
            color: Theme.textMuted
        }
        SegmentedControl {
            id: positionControl
            objectName: "positionControl"
            model: ["1", "2", "3", "4"]
        }
        StatusPill {
            id: connectionPill
            objectName: "connectionPill"
            text: "Connected"
            // wide enough for "Disconnected" and "Connecting…", so the pill keeps its size as the status changes
            Layout.preferredWidth: Math.max(implicitWidth, Theme.px(124))
        }
        AppButton {
            id: recoverButton
            objectName: "recoverButton"
            text: "Recover"
            iconName: "refresh"
            variant: "danger"
            small: true
        }
        Chip {
            id: phyChip
            text: "PHY · BLE_1M"
            tone: "info"
            visible: text !== ""
        }
        Item {
            Layout.fillWidth: true
        }
        AppButton {
            id: searchButton
            objectName: "searchButton"
            text: "Jump to register, page or action    Ctrl K"
            iconName: "search"
            Layout.minimumWidth: 160
            Layout.preferredWidth: Math.min(380, Math.max(240, Theme.px(280)))
            Layout.maximumWidth: 380
        }
        AppButton {
            id: connectionButton
            objectName: "connectionButton"
            text: "Connection"
            iconName: "plug"
        }
        IconButton {
            id: themeButton
            objectName: "themeButton"
            iconName: "moon"
            tip: "Toggle dark mode"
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
