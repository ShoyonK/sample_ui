import QtQuick 2.15

RunPageForm {
    readonly property var vm: app.run

    emptyState.visible: !vm.hasActivity
    content.visible: vm.hasActivity
    titleLabel.text: vm.title
    outcomePill.text: vm.outcomeText
    outcomePill.level: vm.outcomeLevel
    conditionLabel.text: vm.conditionText
    conditionLabel.visible: vm.conditionText !== ""
    summaryLabel.text: vm.summaryText
    summaryLabel.visible: vm.summaryText !== ""
    logLabel.text: vm.logPath
    abortButton.visible: vm.running
    abortButton.enabled: vm.canAbort
    abortButton.tip: vm.canAbort ? "Stops after the current measurement; the rest are cancelled" : vm.abortWhy
    abortButton.onClicked: vm.abort()
    stepsView.model: vm.steps
    phasesView.model: vm.phases
}
