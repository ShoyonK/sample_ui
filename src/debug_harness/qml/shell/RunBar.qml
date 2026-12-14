import QtQuick 2.15

RunBarForm {
    readonly property var vm: app.run

    visible: vm.hasActivity && !vm.planShown
    titleLabel.text: vm.title
    outcomePill.text: vm.pillText
    outcomePill.level: vm.outcomeLevel
    messageLabel.text: vm.messageText
    copyOutcomeButton.visible: vm.outcomeError !== ""
    copyOutcomeButton.tip: "Copy the error, with the failed steps' places in the run log"
    copyOutcomeButton.onClicked: vm.copyOutcome()
    abortButton.visible: vm.running
    abortButton.enabled: vm.canAbort
    abortButton.tip: vm.canAbort ? "Stops after the current measurement; the rest are cancelled" : vm.abortWhy
    abortButton.onClicked: vm.abort()
}
