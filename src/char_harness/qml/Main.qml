import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Window 2.15
import SequenceEditor 1.0
import BenchKit.Theme 1.0 as Kit

// Runtime entry point. Binds MainScreen to the Python `backend` and wires
// every panel/dialog signal to a backend slot. No layout lives here.
ApplicationWindow {
    id: win
    // Opens maximized. The restore size (used when un-maximized) fits the screen.
    width: Math.min(1600, Screen.desktopAvailableWidth)
    height: Math.min(1000, Screen.desktopAvailableHeight)
    minimumWidth: Math.min(Theme.windowMinWidth, Screen.desktopAvailableWidth)
    minimumHeight: Math.min(Theme.windowMinHeight, Screen.desktopAvailableHeight)
    visible: true
    Component.onCompleted: showMaximized()
    title: "Sequence Editor — " + backend.sequenceName + (backend.dirty ? " *" : "")
    // Built-in controls (text fields, dropdowns, checkboxes) inherit this size.
    font.pixelSize: Theme.fontBody
    font.family: Theme.ui
    color: Theme.window

    // The shared theme follows the saved preferences: dark mode and text size, as in SiBench
    Binding {
        target: Kit.Theme
        property: "dark"
        value: prefs.darkMode
    }
    Binding {
        target: Kit.Theme
        property: "fontScale"
        value: prefs.fontScale
    }

    MainScreen {
        id: screen
        anchors.fill: parent
        darkMode: prefs.darkMode
        zoomText: prefs.zoomText

        sequenceName: backend.sequenceName
        filePath: backend.filePath
        dirty: backend.dirty
        startupInfo: backend.startupInfo
        statusText: backend.statusText
        hasErrors: backend.hasErrors
        defaults: backend.defaults
        releaseDir: backend.releaseDir
        conditions: backend.conditions
        selectedCondition: backend.selectedCondition
        selectedConditionLabel: backend.selectedConditionLabel
        selectedIsSweep: backend.selectedIsSweep
        conditionDetail: backend.conditionDetail
        rules: backend.rules
        tags: backend.tags
        coverageHeader: backend.coverageHeader
        coverage: backend.coverage
        coverageInfo: backend.coverageInfo
        coverageEmpty: backend.coverageEmpty
        runCount: backend.runCount
        tempChanges: backend.tempChanges
        duration: backend.duration
        runPlan: backend.runPlan
        cellPanel: backend.cellPanel
    }

    // ------------------------------------------------------------ toolbar
    Connections {
        target: screen.toolbar
        function onNewRequested() { backend.newSequence() }
        function onThemeRequested() { prefs.toggleDarkMode() }
        function onOpenRequested() { backend.open() }
        function onImportRequested() { backend.importXlsx() }
        function onExportRequested() { backend.exportXlsx() }
        function onXmlRequested() { xmlPreview.xml = backend.generateXml(); xmlPreview.open() }
        function onDryRunRequested() { toast.show("Dry run: " + backend.runCount + " runs, " + backend.tempChanges + " temperature changes, about " + backend.duration) }
        function onSaveRequested() {
            backend.save()
            if (backend.hasErrors) validationPopup.openUnderStatus()   // show why it didn't save
        }
        function onValidationRequested() {
            // A press on the pill already closed an open popup (press-outside); don't reopen it.
            if (Date.now() - validationPopup.closedAt > 300) validationPopup.openUnderStatus()
        }
    }

    Shortcut {
        sequence: StandardKey.Save
        // commit the field being typed in first: a shortcut doesn't end its editing
        onActivated: {
            var item = win.activeFocusItem
            if (item && item.editingFinished) item.editingFinished()
            backend.save()
        }
    }
    Shortcut { sequence: StandardKey.Open; onActivated: backend.open() }
    Shortcut { sequences: ["Ctrl+=", "Ctrl++"]; onActivated: prefs.zoomIn() }
    Shortcut { sequence: "Ctrl+-"; onActivated: prefs.zoomOut() }
    Shortcut { sequence: "Ctrl+0"; onActivated: prefs.resetZoom() }

    // ------------------------------------------------------------ panels
    Connections {
        target: screen.defaultsPanel
        function onDefaultEdited(key, text) { backend.setDefault(key, text) }
        function onReleaseDirEdited(text) { backend.setReleaseDir(text) }
        function onReleaseDirBrowseRequested() { backend.browseReleaseDir() }
    }

    Connections {
        target: screen.conditionsPanel
        function onConditionSelected(name) { backend.selectCondition(name) }
        function onAddRequested() { conditionDialog.openFor(backend.conditionForEdit(""), "") }
        function onEditRequested(name) { conditionDialog.openFor(backend.conditionForEdit(name), name) }
        function onRemoveRequested(name) { backend.removeCondition(name) }
        function onUngroupRequested(name) { backend.ungroupSweep(name) }
    }

    Connections {
        target: screen.rulesPanel
        function onAddRequested() { ruleDialog.openFor(backend.ruleForEdit(-1), -1) }
        function onEditRequested(index) { ruleDialog.openFor(backend.ruleForEdit(index), index) }
        function onRemoveRequested(index) { backend.removeRule(index) }
    }

    Connections {
        target: screen.coveragePanel
        function onCellToggled(test, cond) { backend.toggleCell(test, cond) }
        function onCellSelected(test, cond, mode) {
            screen.cellSettingsPanel.error = ""
            backend.selectCell(test, cond, mode)
        }
        function onSplitToggled(test, letter) { backend.toggleSplit(test, letter) }
        function onRemoveTestRequested(test) { backend.removeTest(test) }
        function onAddTestRequested() {
            // what the workspace offers now: set on opening, so the closed dialog doesn't follow every change
            addTestDialog.instances = backend.instanceChoices
            addTestDialog.workspaceRoot = backend.workspaceRoot
            addTestDialog.open()
        }
        function onTagSelected(tag) { backend.setTagFilter(tag) }
        function onSearchEdited(text) { backend.setCoverageSearch(text) }
    }

    Connections {
        target: screen.cellSettingsPanel
        function onPropertyEdited(name, text, scope) {
            screen.cellSettingsPanel.error = backend.setCellProperty(name, text, scope) ? "" : win.lastMessage
        }
        function onPropertyResetRequested(name, scope) {
            screen.cellSettingsPanel.error = ""
            backend.resetCellProperty(name, scope)
        }
        function onClearRequested() {
            screen.cellSettingsPanel.error = ""
            backend.clearSelection()
        }
    }

    // ------------------------------------------------------------ dialogs
    // Each dialog stays open and shows the backend's message if the edit is rejected.
    property string lastMessage: ""

    AddTestDialog {
        id: addTestDialog
        tagNames: backend.tagNames
        onSubmitted: {
            if (backend.addTest(name, tag, description)) close()
            else error = win.lastMessage
        }
    }

    ConditionDialog {
        id: conditionDialog
        overrideFields: backend.overrideFields
        onSubmitted: {
            if (backend.saveCondition(values, original)) close()
            else error = win.lastMessage
        }
        onSubmittedSweep: {
            if (backend.saveSweep(values, original)) close()
            else error = win.lastMessage
        }
        onSweepInputsChanged: {
            var p = backend.sweepPreview(start, end, step)
            sweepOk = p.ok
            sweepTitle = p.title
            sweepTemps = p.temps
        }
    }

    RuleDialog {
        id: ruleDialog
        tagNames: backend.tagNames
        testNames: backend.testNames
        conditionChoices: backend.conditionChoices
        splitLetters: backend.splitLetters
        onSubmitted: {
            if (backend.saveRule(rule, index)) close()
            else error = win.lastMessage
        }
    }

    // Validation details, dropped down from the status pill in the toolbar
    Popup {
        id: validationPopup
        width: Math.min(460, win.width - 24)
        padding: 0
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        background: Item {}
        property double closedAt: 0
        onClosed: closedAt = Date.now()

        function openUnderStatus() {
            var pill = screen.toolbar.statusPill
            var p = pill.mapToItem(null, pill.width, pill.height)
            x = Math.max(12, Math.min(p.x - width, win.width - width - 12))
            y = p.y + 6
            open()
        }

        contentItem: ValidationPanel {
            validation: backend.validation
            subtitle: "updates as you edit"
            maxListHeight: Math.round(win.height * 0.55)
        }
    }

    XmlPreview {
        id: xmlPreview
        width: Math.min(820, win.width - 80)
        height: Math.min(640, win.height - 80)
        onCopied: toast.show("XML copied to clipboard")
    }

    // ------------------------------------------------------------ toast
    Connections {
        target: backend
        function onMessage(text) {
            win.lastMessage = text
            toast.show(text)
        }
    }

    Popup {
        id: toast
        function show(text) { toastText.text = text; open(); toastTimer.restart() }
        x: (win.width - width) / 2
        y: win.height - height - 48
        padding: 0
        closePolicy: Popup.NoAutoClose
        background: Rectangle { radius: 8; color: Theme.text }
        contentItem: Text {
            id: toastText
            color: Theme.textOnDark
            font.pixelSize: Theme.fontBody
            leftPadding: 14
            rightPadding: 14
            topPadding: 10
            bottomPadding: 10
        }
        Timer { id: toastTimer; interval: 3000; onTriggered: toast.close() }
    }
}
