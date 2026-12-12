import QtQuick 2.15

SequencesPageForm {
    readonly property var vm: app.sequences
    readonly property bool hasSequence: vm.selectedName !== ""
    readonly property bool hasStep: vm.selectedStep >= 0
    readonly property bool editable: hasSequence && !vm.running

    newButton.onClicked: vm.newSequence()
    renameButton.enabled: editable
    renameButton.onClicked: vm.renameSequence()
    toActionsButton.enabled: hasSequence
    toActionsButton.onClicked: vm.addToActions()
    deleteButton.enabled: editable
    deleteButton.onClicked: vm.deleteSequence()
    sequenceList.model: vm.sequenceList
    sequenceList.delegate: SequenceRow {
        onActivated: vm.select(index)
    }

    titleLabel.text: vm.selectedName || "No sequence"
    statusChip.text: vm.statusText
    statusChip.tone: vm.statusTone
    codeButton.enabled: hasSequence
    codeButton.onClicked: vm.generateCode()
    // Abort stays while any sequence runs, even with another one selected (one runs at a time)
    readonly property bool anyRunning: vm.runningName !== ""
    runButton.text: !anyRunning ? "Run" : vm.running ? "Abort" : "Abort " + vm.runningName
    runButton.iconName: anyRunning ? "stop" : "play"
    runButton.variant: anyRunning ? "danger" : "run"
    runButton.enabled: anyRunning || (vm.canRun && hasSequence)
    runButton.onClicked: anyRunning ? vm.abort() : vm.run()
    progressBar.width: progressBar.parent.width * vm.progress
    messageLabel.text: vm.message || "Checked actions run in order on the selected DUT; unchecked ones are skipped. Stops at the first error."

    addActionButton.enabled: editable
    addActionButton.onClicked: vm.addAction()
    removeStepButton.enabled: editable && hasStep
    removeStepButton.onClicked: vm.removeSelectedStep()
    stepUpButton.enabled: editable && hasStep
    stepUpButton.onClicked: vm.moveSelectedStep(-1)
    stepDownButton.enabled: editable && hasStep
    stepDownButton.onClicked: vm.moveSelectedStep(1)
    stepList.model: vm.steps
    stepList.delegate: StepRow {
        onActivated: vm.selectStep(index)
    }
    runConsole.model: vm.console
    runConsole.onClearRequested: vm.console.clear()
}
