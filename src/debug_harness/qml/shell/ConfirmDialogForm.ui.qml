import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// A question before an action the user should think about: Recover after a fault (H-RUN-11), quitting with a
// session open (H-RUN-13).
ColumnLayout {
    id: root
    width: 480
    spacing: 14

    property alias titleLabel: titleLabel
    property alias messageLabel: messageLabel
    property alias errorLabel: errorLabel
    property alias cancelButton: cancelButton
    property alias okButton: okButton

    Text {
        id: titleLabel
        objectName: "confirmTitle"
        Layout.fillWidth: true
        Layout.topMargin: 20
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        text: "Recover position 1?"
        wrapMode: Text.WordWrap
        font.family: Theme.fontUi
        font.pixelSize: Theme.fontLg
        font.weight: Font.DemiBold
        color: Theme.textPrimary
    }
    Text {
        id: messageLabel
        objectName: "confirmMessage"
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        text: "After a fault the bench state is unknown."
        wrapMode: Text.WordWrap
        font.family: Theme.fontUi
        font.pixelSize: Theme.fontSm
        color: Theme.textPrimary
    }
    Text {
        id: errorLabel
        objectName: "confirmError"
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        text: "Couldn't close the session"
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
            id: cancelButton
            objectName: "confirmCancelButton"
            text: "Cancel"
        }
        AppButton {
            id: okButton
            objectName: "confirmOkButton"
            text: "Recover"
            variant: "primary"
        }
    }
}
