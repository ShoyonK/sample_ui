import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Window 2.15
import BenchKit.Theme 1.0

// Connect to DUT, as a drop-down under the top bar's status pill (anchorItem). A press outside it or Escape
// closes it, as does the pill again (CloseOnPressOutsideParent leaves a press on the pill alone: otherwise the
// press closed it and the click opened it again). However it closes, the ViewModel hears of it, or the next
// click on the pill would find it "already open".
Popup {
    id: sheet
    objectName: "connectSheet"
    readonly property var vm: app.connection
    property Item anchorItem: null

    parent: anchorItem
    x: 0
    y: anchorItem ? anchorItem.height + 4 : 0
    margins: Theme.s2   // stays inside the window
    width: Math.max(420, Theme.px(420))
    // down to just above the status bar, or less on a tall window
    readonly property real room: anchorItem && anchorItem.Window.window
        ? anchorItem.Window.height - Math.max(28, Theme.px(28)) - Math.max(48, Theme.px(48))
          - Math.max(26, Theme.px(26)) - Theme.s2 : 600
    height: Math.min(Math.max(600, Theme.px(600)), room)
    padding: 1
    modal: false
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
    readonly property bool shown: vm.sheetOpen
    onShownChanged: shown ? open() : close()
    Component.onCompleted: if (shown) open()
    onClosed: if (vm.sheetOpen) vm.closeSheet()

    background: Rectangle {
        radius: Theme.radius
        color: Theme.surface
        border.color: Theme.borderStrong
    }

    contentItem: ConnectSheetForm {
        clip: true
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
