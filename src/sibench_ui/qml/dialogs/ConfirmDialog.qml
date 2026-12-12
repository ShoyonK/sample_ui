import QtQuick 2.15
import BenchKit.Components 1.0

ModalDialog {
    id: dialog
    objectName: "confirmDialog"
    readonly property var vm: app.dialogs
    readonly property var req: vm.confirm

    shown: req.title !== undefined

    contentItem: ConfirmDialogForm {
        header.title: dialog.req.title || ""
        header.message: dialog.req.message || ""
        header.tone: dialog.req.tone === "danger" ? "danger" : "warn"
        details.rows: dialog.req.details || []
        details.emphasisKey: "New value"
        warningBox.visible: !!dialog.req.warning
        warningLabel.text: dialog.req.warning || ""
        dontShowBox.visible: !!dialog.req.allowDontShow
        confirmButton.text: dialog.req.confirmText || "Confirm"
        confirmButton.variant: dialog.req.tone === "danger" ? "danger" : "primary"
        // unticked on Cancel too: left ticked, the next confirm offering it (a critical write) opened ticked,
        // and confirming that one turned the confirmation off without the user choosing to
        cancelButton.onClicked: {
            dontShowBox.checked = false
            dialog.vm.answerConfirm(false, false)
        }
        confirmButton.onClicked: {
            dialog.vm.answerConfirm(true, dontShowBox.checked)
            dontShowBox.checked = false
        }
    }
}
