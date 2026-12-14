import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// The question at startup (H-RUN-14): which DUT position to work on, then Connect opens a session there.
ColumnLayout {
    id: root
    width: 480
    spacing: 14

    property alias titleLabel: titleLabel
    property alias messageLabel: messageLabel
    property alias positionPicker: positionPicker
    property alias positionLabel: positionLabel
    property alias errorLabel: errorLabel
    property alias laterButton: laterButton
    property alias connectButton: connectButton

    Text {
        id: titleLabel
        objectName: "startupTitle"
        Layout.fillWidth: true
        Layout.topMargin: 20
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        text: "Which DUT position?"
        wrapMode: Text.WordWrap
        font.family: Theme.fontUi
        font.pixelSize: Theme.fontLg
        font.weight: Font.DemiBold
        color: Theme.textPrimary
    }
    Text {
        id: messageLabel
        objectName: "startupMessage"
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        text: "Connect opens a session on it with the configuration on Setup."
        wrapMode: Text.WordWrap
        font.family: Theme.fontUi
        font.pixelSize: Theme.fontSm
        color: Theme.textPrimary
    }
    SegmentedControl {
        id: positionPicker
        objectName: "startupPositions"
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        model: ["Position 1", "Position 2", "Position 3", "Position 4"]
    }
    Text {
        id: positionLabel
        objectName: "startupPositionState"
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        text: "Free"
        wrapMode: Text.WordWrap
        font.family: Theme.fontUi
        font.pixelSize: Theme.fontSm
        color: Theme.textMuted
    }
    Text {
        id: errorLabel
        objectName: "startupError"
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        text: "Close the session on position 1 first"
        wrapMode: Text.WordWrap
        font.family: Theme.fontUi
        font.pixelSize: Theme.fontXs
        color: Theme.dangerFg
    }
    RowLayout {
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        Layout.bottomMargin: 18
        spacing: Theme.s2

        Item {
            Layout.fillWidth: true
        }
        AppButton {
            id: laterButton
            objectName: "startupLaterButton"
            text: "Not now"
        }
        AppButton {
            id: connectButton
            objectName: "startupConnectButton"
            text: "Connect"
            variant: "primary"
        }
    }
}
