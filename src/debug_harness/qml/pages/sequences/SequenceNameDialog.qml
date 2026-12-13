import QtQuick 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0
import "../../shell"

// New… and Save As… ask for a name; Delete asks to confirm. The ViewModel says which (dialog) and why a name
// can't be used (dialogError).
ModalDialog {
    id: dialog
    objectName: "sequenceNameDialog"
    readonly property var vm: app.sequences
    // set as it opens, not bound: while it fades out the mode is already ""
    property string mode: ""

    shown: vm.dialog !== ""
    onAboutToShow: {
        mode = vm.dialog
        form.nameField.text = mode === "saveAs" ? vm.currentName + " copy" : ""
    }
    onOpened: if (mode !== "delete") form.nameField.forceActiveFocus()

    contentItem: ProfileDialogForm {
        id: form
        titleLabel.text: dialog.mode === "new" ? "New Sequence"
                         : dialog.mode === "saveAs" ? "Save Sequence As" : "Delete " + dialog.vm.currentName + "?"
        fieldLabel.text: "Sequence"
        fieldLabel.visible: dialog.mode !== "delete"
        nameField.placeholderText: "Sequence name"
        nameField.visible: dialog.mode !== "delete"
        nameField.onAccepted: if (nameField.text.trim() !== "") dialog.vm.confirmDialog(nameField.text)
        profileBox.visible: false
        errorLabel.text: dialog.vm.dialogError !== "" ? dialog.vm.dialogError
                         : dialog.mode === "delete" ? "Its file is deleted. This can't be undone." : ""
        errorLabel.visible: errorLabel.text !== ""
        errorLabel.color: dialog.vm.dialogError !== "" ? Theme.dangerFg : Theme.textMuted
        okButton.text: dialog.mode === "new" ? "Make" : dialog.mode === "saveAs" ? "Save" : "Delete"
        okButton.enabled: dialog.mode === "delete" || nameField.text.trim() !== ""
        okButton.onClicked: dialog.vm.confirmDialog(nameField.text)
        cancelButton.onClicked: dialog.vm.cancelDialog()
    }
    Shortcut {
        sequence: "Esc"
        enabled: dialog.visible
        onActivated: dialog.vm.cancelDialog()
    }
}
