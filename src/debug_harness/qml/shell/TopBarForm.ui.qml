import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

Rectangle {
    id: root
    implicitHeight: Math.max(48, Theme.px(48))
    color: Theme.surface

    property alias positionChip: positionChip
    property alias statePill: statePill
    property alias sessionButton: sessionButton
    property alias recoverButton: recoverButton
    property alias sibenchButton: sibenchButton
    property alias disconnectButton: disconnectButton
    property alias saveProfileButton: saveProfileButton
    property alias loadProfileButton: loadProfileButton
    property alias themeButton: themeButton

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 14
        anchors.rightMargin: 14
        spacing: Theme.s3

        Text {
            text: "Debug Harness"
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontLg
            font.weight: Font.DemiBold
            color: Theme.textPrimary
        }
        Chip {
            id: positionChip
            objectName: "positionChip"
            text: "LAB-FAKE-01 · Pos 1 · EFR32"
            mono: true
        }
        StatusPill {
            id: statePill
            objectName: "statePill"
            text: "Initialized"
            Layout.preferredWidth: Math.max(implicitWidth, Theme.px(118))
        }
        AppButton {
            id: sessionButton
            objectName: "sessionButton"
            text: "Open session"
            iconName: "plug"
        }
        AppButton {
            id: recoverButton
            objectName: "recoverButton"
            text: "Recover"
            iconName: "refresh"
            variant: "danger"
            small: true
        }
        AppButton {
            id: sibenchButton
            objectName: "sibenchButton"
            text: "Open in SiBench"
            iconName: "cpu"
            small: true
        }
        AppButton {
            id: disconnectButton
            objectName: "disconnectButton"
            text: "Disconnect DUT"
            iconName: "close"
            small: true
        }
        Item {
            Layout.fillWidth: true
        }
        AppButton {
            id: saveProfileButton
            objectName: "saveProfileButton"
            text: "Save Profile…"
            iconName: "save"
        }
        AppButton {
            id: loadProfileButton
            objectName: "loadProfileButton"
            text: "Load Profile…"
            iconName: "upload"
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
