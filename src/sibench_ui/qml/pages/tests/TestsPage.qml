import QtQuick 2.15

TestsPageForm {
    id: page
    readonly property var vm: app.stationTests

    // pages load on first visit; showing it again retries a list that failed
    Component.onCompleted: vm.ensureLoaded()
    onVisibleChanged: if (visible) vm.ensureLoaded()

    testList.model: vm.catalogue
    testList.delegate: TestListRow {
        enabled: !vm.running   // the rows lock during a run; the list still scrolls
        onToggled: vm.toggle(index)
    }
    listMessage.text: vm.emptyText
    listMessage.visible: vm.emptyText !== ""
    retryButton.visible: vm.loadFailed
    retryButton.onClicked: vm.reload()

    statusChip.visible: vm.statusText !== ""
    statusChip.text: vm.statusText
    statusChip.tone: vm.verdict === "running" ? "info" : vm.verdict === "pass" ? "ok"
                   : vm.verdict === "fail" ? "danger" : vm.verdict === "stopped" ? "warn" : "mute"
    runButton.enabled: vm.canRun
    runButton.onClicked: vm.run()
    stopButton.enabled: vm.running
    stopButton.onClicked: vm.stop()
    exportButton.enabled: vm.hasRun && !vm.running
    exportButton.onClicked: vm.exportResults()

    currentLabel.text: vm.currentText
    elapsedLabel.text: vm.elapsedText
    progressBar.width: progressBar.parent.width * vm.progress
    resultList.model: vm.results
    resultList.onCountChanged: resultList.positionViewAtEnd()   // the newest result stays in view
    resultList.delegate: TestResultRow {
        columns: page.resultColumns
        onActivated: vm.selectResult(index)
    }
    emptyResults.visible: !vm.hasRun
    output.model: vm.output
    output.title: vm.outputTitle
}
