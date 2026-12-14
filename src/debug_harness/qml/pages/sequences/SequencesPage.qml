import QtQuick 2.15
import BenchKit.Theme 1.0
import "../tests"

SequencesPageForm {
    id: page
    readonly property var vm: app.sequences
    readonly property var xml: app.tests       // the selected entry is the Tests page's current instance
    onVisibleChanged: if (visible) vm.reselect()   // Tests may have shown another instance meanwhile

    collapseButton.onClicked: vm.collapseAll()
    treeView.model: vm.tree
    addButton.enabled: vm.hasSequence && vm.pickedCount > 0
    addButton.text: vm.pickedCount > 0 ? "Add Selected (" + vm.pickedCount + ")" : "Add Selected"
    addButton.tip: !vm.hasSequence ? "Make or open a sequence first"
                 : vm.pickedCount > 0 ? "Adds them after the selected instance" : "Click instances to select them"
    addButton.onClicked: vm.addPicked()

    sequenceBox.model: vm.names
    sequenceBox.currentIndex: vm.names.indexOf(vm.currentName)
    sequenceBox.displayText: vm.currentName !== "" ? vm.currentName
                             : (vm.names.length ? "Choose a sequence" : "No sequences yet")
    sequenceBox.onActivated: function(index) {
        vm.openSequence(vm.names[index])
        // back to the one open: a pick that couldn't be opened doesn't stay shown
        page.sequenceBox.currentIndex = Qt.binding(function() { return vm.names.indexOf(vm.currentName) })
    }
    newButton.onClicked: vm.startNew()
    newButton.tip: "Makes an empty sequence"
    saveAsButton.enabled: vm.hasSequence
    saveAsButton.tip: vm.hasSequence ? "Saves a copy under another name" : "Open a sequence first"
    saveAsButton.onClicked: vm.startSaveAs()
    deleteButton.enabled: vm.hasSequence
    deleteButton.tip: vm.hasSequence ? "Deletes this sequence's file" : "Open a sequence first"
    deleteButton.onClicked: vm.startDelete()

    emptyState.visible: !vm.hasSequence
    orderPane.visible: vm.hasSequence
    countLabel.text: vm.countText
    problemChip.text: vm.problemText
    problemChip.visible: vm.problemText !== ""
    entryList.model: vm.entries
    removeButton.enabled: vm.canRemove
    removeButton.onClicked: vm.remove()
    upButton.enabled: vm.canMoveUp
    upButton.onClicked: vm.moveUp()
    downButton.enabled: vm.canMoveDown
    downButton.onClicked: vm.moveDown()
    clearButton.enabled: vm.canClear
    clearButton.onClicked: vm.clear()
    fileConditionLabel.text: vm.fileCondition
    fileConditionLabel.visible: vm.fileCondition !== ""
    fileProblemsLabel.text: vm.fileProblems
    fileProblemsLabel.visible: vm.fileProblems !== ""

    conditionLabel.text: vm.conditionText
    runOnceButton.enabled: vm.canRunOnce
    runOnceButton.busy: vm.busy
    runOnceButton.tip: vm.canRunOnce ? "Opens a session, runs the sequence, cleans up" : vm.runOnceWhy
    runOnceButton.onClicked: vm.runOnce()
    runSequenceButton.enabled: vm.canRunSequence
    runSequenceButton.busy: vm.busy
    runSequenceButton.tip: vm.canRunSequence ? "Runs the sequence in the open session" : vm.runSequenceWhy
    runSequenceButton.onClicked: vm.runSequence()

    // the editor shows the selected entry's instance only: one the workspace doesn't have leaves it empty
    readonly property bool missingInstance: vm.selectedMissing
    xmlEmpty.visible: !vm.hasSequence || vm.selectedIndex < 0 || !xml.hasCurrent || missingInstance
                      || xml.currentName !== vm.selectedInstance
    xmlEmpty.title: missingInstance ? "Not in the workspace" : "No instance selected"
    xmlEmpty.body: missingInstance ? vm.selectedInstance + " isn't in the workspace, so there's no XML to show."
                                   : "Select one in the run order to see and edit its XML."
    xmlName.text: xml.currentName
    editor.code: xml.text
    editor.readOnly: !xml.editable
    editor.placeholder: xml.editorNote
    editor.errorLines: xml.errorLines
    editor.warningLines: xml.warningLines
    editor.onEdited: xml.editText(text)
    editor.onDocumentReady: xml.attachHighlighter(doc, Theme.dark)
    revertButton.enabled: xml.edited && xml.editable
    revertButton.tip: xml.edited ? "Back to the file as saved" : "No changes"
    revertButton.onClicked: xml.revert()
    problemsList.model: xml.problems

    Connections {
        target: page.problemsList
        function onLineChosen(line) { page.editor.goToLine(line) }
    }
    Connections {
        target: Theme
        function onDarkChanged() { page.xml.attachHighlighter(page.editor.editor.textDocument, Theme.dark) }
    }

    SequenceNameDialog { }
}
