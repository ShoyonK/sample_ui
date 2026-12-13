import QtQuick 2.15
import BenchKit.Theme 1.0

TestsPageForm {
    id: page
    readonly property var vm: app.tests

    rootLabel.text: vm.root
    collapseButton.onClicked: vm.collapseAll()
    treeView.model: vm.tree
    emptyState.visible: !vm.hasCurrent
    emptyState.title: vm.missingNote !== "" ? "Instance not found" : "Choose an instance"
    emptyState.body: vm.missingNote !== "" ? vm.missingNote : "Its XML opens here, ready to edit and run."
    detail.visible: vm.hasCurrent
    nameLabel.text: vm.currentName
    metaLabel.text: vm.currentMeta
    problemChip.text: vm.problemText
    problemChip.visible: vm.problemText !== ""
    problemChip.tone: vm.problemTone
    problemsList.model: vm.problems
    fileNotice.visible: vm.conflict
    reloadFileButton.onClicked: vm.reloadFile()
    reloadFileButton.tip: "Drop your edits and show the file as it is now"
    overwriteButton.onClicked: vm.overwriteFile()
    overwriteButton.tip: "Save your edits over the changed file"
    editor.code: vm.text
    editor.readOnly: !vm.editable
    editor.placeholder: vm.editorNote
    editor.errorLines: vm.errorLines                                    // H-XML-2
    editor.warningLines: vm.warningLines
    editor.onEdited: vm.editText(text)
    editor.onDocumentReady: vm.attachHighlighter(doc, Theme.dark)       // H-XML-1
    revertButton.enabled: vm.edited && vm.editable
    revertButton.tip: vm.edited ? "Back to the file as saved" : "No changes"
    revertButton.onClicked: vm.revert()
    conditionLabel.text: vm.conditionText
    runOnceButton.enabled: vm.canRunOnce
    runOnceButton.busy: vm.busy
    runOnceButton.tip: vm.canRunOnce ? "Opens a session, runs this instance, cleans up: for when no session is open"
                                     : vm.runOnceWhy
    runOnceButton.onClicked: vm.runOnce()     // the Run page shows once the run starts
    runTestButton.enabled: vm.canRunTest
    runTestButton.busy: vm.busy
    runTestButton.tip: vm.canRunTest ? "Runs this instance in the open session" : vm.runTestWhy
    runTestButton.onClicked: vm.runTest()

    Connections {
        target: page.problemsList
        function onLineChosen(line) { page.editor.goToLine(line) }
    }
    Connections {
        target: Theme
        function onDarkChanged() { page.vm.attachHighlighter(page.editor.editor.textDocument, Theme.dark) }
    }
}
