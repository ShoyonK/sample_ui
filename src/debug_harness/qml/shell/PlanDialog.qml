import QtQuick 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

ModalDialog {
    id: dialog
    objectName: "planDialog"
    readonly property var vm: app.run

    shown: vm.planShown
    dialogWidth: 640

    contentItem: PlanDialogForm {
        // the lists scroll inside the dialog, so it never grows past the window
        listMax: Math.max(120, (dialog.parent ? dialog.parent.height : 800) * 0.3)
        titleLabel.text: dialog.vm.title
        factsRepeater.model: dialog.vm.facts
        issuesView.model: dialog.vm.issues
        issuesView.visible: issuesView.count > 0
        issuesTitle.visible: issuesView.count > 0
        copyProblemsButton.onClicked: dialog.vm.copyProblems()
        stepsTitle.text: dialog.vm.summaryText !== "" ? "Steps · " + dialog.vm.summaryText : "Steps"
        stepsView.model: dialog.vm.steps
        startWhyLabel.text: dialog.vm.canStart ? "" : dialog.vm.startWhy
        discardButton.tip: "Drops this plan without running it"
        discardButton.onClicked: dialog.vm.discard()
        startButton.enabled: dialog.vm.canStart
        startButton.tip: dialog.vm.canStart ? "Runs this plan exactly as shown" : dialog.vm.startWhy
        startButton.onClicked: dialog.vm.start()
    }
    Shortcut {
        sequence: "Esc"
        enabled: dialog.visible
        onActivated: dialog.vm.discard()
    }
}
