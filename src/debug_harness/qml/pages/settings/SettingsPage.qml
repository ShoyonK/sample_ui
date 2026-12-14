import QtQuick 2.15

SettingsPageForm {
    readonly property var vm: app.settings

    hostField.value: vm.host
    hostField.invalid: vm.hostError !== ""
    hostField.onTextEdited: {
        vm.setHost(hostField.text)
        hostField.edited = false    // typed text is in the ViewModel: keep following it (Revert, Use Defaults)
    }
    hostField.onAccepted: vm.save()
    hostError.text: vm.hostError
    hostError.visible: vm.hostError !== ""
    portField.value: vm.port
    portField.invalid: vm.portError !== ""
    portField.onTextEdited: {
        vm.setPort(portField.text)
        portField.edited = false
    }
    portField.onAccepted: vm.save()
    portError.text: vm.portError
    portError.visible: vm.portError !== ""
    addressNote.text: vm.addressNote
    defaultsButton.onClicked: vm.useDefaults()
    defaultsButton.tip: "127.0.0.1 and the station's standard port"
    revertButton.enabled: vm.edited
    revertButton.onClicked: vm.revert()
    saveButton.enabled: vm.canSave
    saveButton.onClicked: vm.save()

    darkBox.checked: app.darkMode
    darkBox.onToggled: app.toggleDarkMode()
    zoomOutButton.enabled: app.canZoomOut
    zoomOutButton.tip: "Smaller text (Ctrl+-)"
    zoomOutButton.onClicked: app.zoomOut()
    zoomLabel.text: app.zoomText
    zoomInButton.enabled: app.canZoomIn
    zoomInButton.tip: "Larger text (Ctrl+=)"
    zoomInButton.onClicked: app.zoomIn()
    zoomResetButton.onClicked: app.resetZoom()
}
