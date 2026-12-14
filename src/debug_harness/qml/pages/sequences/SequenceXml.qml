import QtQuick 2.15
import BenchKit.Theme 1.0

// The selected entry's XML: below the run order (inWindow false) or in its own window. Both edit the Tests page's
// current instance, so an edit in one shows in the other; while it's popped out, the page says where it is.
SequenceXmlForm {
    id: panel
    readonly property var vm: app.sequences
    readonly property var xml: app.tests       // the selected entry is the Tests page's current instance
    property bool inWindow: false
    readonly property bool away: vm.xmlPoppedOut && !inWindow   // the page's panel while the window has it

    // the editor shows the selected entry's instance only: one the workspace doesn't have leaves it empty
    readonly property bool missingInstance: vm.selectedMissing
    readonly property bool nothing: !vm.hasSequence || vm.selectedIndex < 0 || !xml.hasCurrent || missingInstance
                                    || xml.currentName !== vm.selectedInstance
    xmlEmpty.visible: away || nothing
    editorColumn.visible: !xmlEmpty.visible
    xmlEmpty.title: away ? "In its own window" : missingInstance ? "Not in the workspace" : "No instance selected"
    xmlEmpty.body: away ? "Close that window to bring the XML back here."
                 : missingInstance ? vm.selectedInstance + " isn't in the workspace, so there's no XML to show."
                 : "Select one in the run order to see and edit its XML."
    xmlName.text: nothing ? "" : xml.currentName
    popButton.visible: !inWindow && !vm.xmlPoppedOut
    popButton.onClicked: vm.popOutXml()
    editor.code: xml.text
    editor.readOnly: !xml.editable
    editor.placeholder: xml.editorNote
    editor.errorLines: xml.errorLines
    editor.warningLines: xml.warningLines
    editor.onEdited: xml.editText(text)
    editor.onDocumentReady: xml.attachHighlighter(doc, Theme.dark)
    revertButton.visible: !away
    revertButton.enabled: xml.edited && xml.editable && !nothing
    revertButton.tip: xml.edited ? "Back to the file as saved" : "No changes"
    revertButton.onClicked: xml.revert()
    problemsList.model: xml.problems

    Connections {
        target: panel.problemsList
        function onLineChosen(line) { panel.editor.goToLine(line) }
    }
    Connections {
        target: Theme
        function onDarkChanged() { panel.xml.attachHighlighter(panel.editor.editor.textDocument, Theme.dark) }
    }
}
