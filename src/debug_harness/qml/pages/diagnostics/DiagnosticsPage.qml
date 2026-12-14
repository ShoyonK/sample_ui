import QtQuick 2.15

DiagnosticsPageForm {
    id: page
    readonly property var vm: app.diagnostics

    // opening the page asks for a fresh snapshot (H-DIAG-1 "on request")
    onVisibleChanged: if (visible) vm.take()

    takeButton.onClicked: vm.take()
    takeButton.busy: vm.taking
    takeButton.tip: "Takes it again from what the station already holds: no DUT or instrument is touched"
    copyButton.enabled: vm.hasSnapshot
    copyButton.onClicked: vm.copyAll()
    exportButton.enabled: vm.hasSnapshot
    exportButton.tip: "Saves it as JSON or text, with the time and schema version"
    exportButton.onClicked: vm.export()
    takenLabel.text: vm.takenText
    snapshotEmpty.visible: !vm.hasSnapshot
    snapshotList.visible: vm.hasSnapshot
    snapshotList.model: vm.rows

    firmwareNote.text: vm.firmwareNote
    firmwareNote.visible: vm.firmwareNote !== ""
    firmwareRows.model: vm.firmwareRows
    firmwareStatus.text: vm.firmwareStatus
    firmwareStatus.visible: vm.firmwareStatus !== ""
    changedFiles.model: vm.changedFiles
    targetLabel.text: vm.target
    targetLabel.visible: vm.target !== ""
    refreshMessage.text: vm.refreshMessage
    refreshMessage.visible: vm.refreshing
    refreshButton.enabled: vm.canRefresh
    refreshButton.busy: vm.refreshing
    refreshButton.tip: vm.canRefresh ? "Reloads the firmware and bindings, and reconfigures the DUT if needed"
                                     : vm.refreshWhy
    refreshButton.onClicked: vm.refreshFirmware()

    modulesTitle.text: vm.modulesTitle
    modulesSummary.text: vm.modulesSummary
    modulesSummary.visible: vm.modulesSummary !== ""
    modulesNote.text: vm.modulesNote
    modulesNote.visible: vm.modulesNote !== ""
    modulesList.model: vm.modules
}
