import QtQuick 2.15
import BenchKit.Components 1.0

ModalDialog {
    id: dialog
    objectName: "confirmDialog"

    shown: app.confirmKind !== ""

    contentItem: ConfirmDialogForm {
        titleLabel.text: app.confirmTitle
        messageLabel.text: app.confirmText
        errorLabel.text: app.confirmError
        errorRow.visible: app.confirmError !== ""
        copyErrorButton.onClicked: app.copyConfirmError()
        okButton.text: app.confirmButton
        okButton.busy: app.confirmBusy
        okButton.enabled: !app.confirmBusy
        okButton.onClicked: app.confirm()
        cancelButton.text: app.confirmKind === "quit" ? "Keep open" : "Cancel"
        cancelButton.onClicked: app.cancelConfirm()
    }
    Shortcut {
        sequence: "Esc"
        enabled: dialog.visible
        onActivated: app.cancelConfirm()
    }
}
