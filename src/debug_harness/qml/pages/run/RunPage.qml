import QtQuick 2.15
import BenchKit.Theme 1.0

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
    copyOutcomeButton.visible: vm.outcomeError !== ""
    copyOutcomeButton.onClicked: vm.copyOutcome()
    copyProblemsButton.onClicked: vm.copyProblems()
    startButton.visible: vm.planShown
    startButton.enabled: vm.canStart
    startButton.tip: vm.canStart ? "Runs this plan exactly as shown" : vm.startWhy
    startButton.onClicked: vm.start()
    discardButton.visible: vm.planShown
    discardButton.tip: "Drops this plan without running it"
    discardButton.onClicked: vm.discard()
    startWhyLabel.text: vm.startWhy
    startWhyLabel.visible: vm.planShown && !vm.canStart && vm.startWhy !== ""
    stepsView.model: vm.steps
    sideTitle.text: vm.planShown ? "Plan" : "Set-up and cleanup"
    phasesView.visible: !vm.planShown
    phasesView.model: vm.phases
    planColumn.visible: vm.planShown
    factsRepeater.model: vm.facts
    issuesView.model: vm.issues
    issuesView.visible: vm.planShown && issuesView.count > 0
    issuesTitle.visible: issuesView.visible
    // the plan's file paths need more room than the set-up lines
    // never more than half the page, so the steps keep room when zoomed in on a small window
    sideWidth: Math.min(width * 0.5, vm.planShown ? Math.max(360, Theme.px(420)) : Math.max(300, Theme.px(320)))
}
