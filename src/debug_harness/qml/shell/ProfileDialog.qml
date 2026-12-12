import QtQuick 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

ModalDialog {
    id: dialog
    objectName: "profileDialog"
    readonly property var vm: app.setup
    // Set as it opens, not bound: while it fades out, profileMode is already "" and a binding would turn
    // "Save Profile" into "Load Profile" in front of the user
    property bool saving: false

    shown: vm.profileMode !== ""
    onAboutToShow: {
        saving = vm.profileMode === "save"
        form.nameField.text = ""      // a new name each time: the last one would overwrite that profile
    }
    onOpened: if (saving) form.nameField.forceActiveFocus()

    contentItem: ProfileDialogForm {
        id: form
        titleLabel.text: dialog.saving ? "Save Profile" : "Load Profile"
        nameField.visible: dialog.saving
        nameField.onAccepted: if (nameField.text.trim() !== "") dialog.vm.saveProfile(nameField.text)
        profileBox.visible: !dialog.saving
        profileBox.model: dialog.vm.profileNames
        errorLabel.text: dialog.vm.profileError !== "" ? dialog.vm.profileError
                         : (!dialog.saving && dialog.vm.profileNames.length === 0 ? "No profiles saved yet" : "")
        errorLabel.visible: errorLabel.text !== ""
        errorLabel.color: dialog.vm.profileError !== "" ? Theme.dangerFg : Theme.textMuted
        okButton.text: dialog.saving ? "Save" : "Load"
        okButton.enabled: dialog.saving ? nameField.text.trim() !== "" : profileBox.currentIndex >= 0
        okButton.onClicked: dialog.saving ? dialog.vm.saveProfile(nameField.text)
                                          : dialog.vm.loadProfile(profileBox.currentText)
        cancelButton.onClicked: dialog.vm.closeProfiles()
    }
    // the modal popup takes keys before its content: Escape is a shortcut while it's open
    Shortcut {
        sequence: "Esc"
        enabled: dialog.visible
        onActivated: dialog.vm.closeProfiles()
    }
}
