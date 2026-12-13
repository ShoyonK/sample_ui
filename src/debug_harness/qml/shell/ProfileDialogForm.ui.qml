import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// Save the Setup configuration under a name, or load one (H-CFG-4).
ColumnLayout {
    id: root
    width: 440
    spacing: 14

    property alias titleLabel: titleLabel
    property alias fieldLabel: fieldLabel
    property alias nameField: nameField
    property alias profileBox: profileBox
    property alias errorLabel: errorLabel
    property alias cancelButton: cancelButton
    property alias okButton: okButton

    Text {
        id: titleLabel
        objectName: "profileTitle"
        Layout.fillWidth: true
        Layout.topMargin: 20
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        text: "Save Profile"
        font.family: Theme.fontUi
        font.pixelSize: Theme.fontLg
        font.weight: Font.DemiBold
        color: Theme.textPrimary
    }
    ColumnLayout {
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        spacing: Theme.s1

        Text {
            id: fieldLabel
            text: "Profile"
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontSm
            color: Theme.textMuted
        }
        AppTextField {
            id: nameField
            objectName: "profileNameField"
            Layout.fillWidth: true
            placeholderText: "Profile name"
        }
        AppComboBox {
            id: profileBox
            objectName: "profileBox"
            Layout.fillWidth: true
            accessibleName: "Profile"
            model: ["bring-up", "efx-cold"]
        }
        Text {
            id: errorLabel
            objectName: "profileError"
            Layout.fillWidth: true
            text: "No profile named efx"
            wrapMode: Text.WordWrap
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontXs
            color: Theme.dangerFg
        }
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
            objectName: "profileCancelButton"
            text: "Cancel"
        }
        AppButton {
            id: okButton
            objectName: "profileOkButton"
            text: "Save"
            variant: "primary"
        }
    }
}
