import QtQuick 2.15
import BenchKit.Components 1.0

ModalDialog {
    id: dialog
    objectName: "startupDialog"
    readonly property var vm: app.startup

    shown: vm.shown

    contentItem: StartupDialogForm {
        messageLabel.text: "Connect opens a session on it with the configuration on Setup: the DUT is connected "
                           + "(and powered, if Setup says so) and the instruments are checked. The bar above "
                           + "the console shows the progress."
        positionPicker.model: dialog.vm.positions
        positionPicker.currentIndex: dialog.vm.currentIndex
        positionPicker.enabled: !dialog.vm.waiting
        positionPicker.onActivated: function(index) { dialog.vm.choose(index) }
        positionLabel.text: dialog.vm.positionText
        errorLabel.text: dialog.vm.error
        errorLabel.visible: dialog.vm.error !== ""
        laterButton.onClicked: dialog.vm.notNow()
        connectButton.busy: dialog.vm.waiting
        connectButton.enabled: !dialog.vm.waiting
        connectButton.onClicked: dialog.vm.connectPosition()
    }
    // the modal popup takes keys before its content: Escape is a shortcut while it's open
    Shortcut {
        sequence: "Esc"
        enabled: dialog.visible
        onActivated: dialog.vm.notNow()
    }
}
