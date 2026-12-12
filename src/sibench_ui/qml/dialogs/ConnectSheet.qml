import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0

Drawer {
    id: sheet
    objectName: "connectSheet"
    readonly property var vm: app.connection

    edge: Qt.RightEdge
    width: 420
    y: Math.max(28, Theme.px(28)) + Math.max(48, Theme.px(48))
    height: parent ? parent.height - y - Math.max(26, Theme.px(26)) : 800
    modal: false
    interactive: false
    // Non-modal so the app stays usable beside it: a click elsewhere doesn't close it, Escape does. However it
    // closes, the ViewModel hears of it, or the next Connection click would find it "already open".
    closePolicy: Popup.CloseOnEscape
    readonly property bool shown: vm.sheetOpen
    onShownChanged: shown ? open() : close()
    Component.onCompleted: if (shown) open()
    onClosed: if (vm.sheetOpen) vm.closeSheet()
    background: Item {}

    contentItem: ConnectSheetForm {
        closeIcon.onClicked: sheet.vm.closeSheet()
        positionControl.currentIndex: sheet.vm.position - 1
        positionControl.onActivated: sheet.vm.setPosition(index + 1)
        configTypeControl.currentIndex: sheet.vm.configTypeIndex
        configTypeControl.onActivated: sheet.vm.setConfigTypeIndex(index)
        configFileField.text: sheet.vm.configFile
        configFileField.onEditingFinished: sheet.vm.setConfigFile(configFileField.text)
        overrideBox.checked: sheet.vm.override
        overrideBox.onClicked: sheet.vm.setOverride(overrideBox.checked)
        hostField.enabled: sheet.vm.override
        hostField.text: sheet.vm.rpcHost
        hostField.onTextEdited: sheet.vm.setRpcHost(hostField.text)
        portField.enabled: sheet.vm.override
        portField.text: sheet.vm.rpcPort
        portField.onTextEdited: sheet.vm.setRpcPort(portField.text)
        consoleList.model: sheet.vm.console
        disconnectButton.enabled: sheet.vm.connected && !sheet.vm.busy
        disconnectButton.onClicked: sheet.vm.disconnectDut()
        closeButton.onClicked: sheet.vm.closeSheet()
        connectButton.text: sheet.vm.busy ? "Connecting…" : "Connect"
        connectButton.busy: sheet.vm.busy
        connectButton.enabled: !sheet.vm.busy
        connectButton.onClicked: sheet.vm.connect()
    }
}
