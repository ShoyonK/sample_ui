import QtQuick 2.15
import QtQuick.Controls 2.15

// Add or edit a rule. Call openFor(values, index); index -1 means add.
// Emits submitted(rule, index); the caller closes it on success.
Popup {
    id: dlg
    property var tagNames: []
    property var testNames: []
    property var conditionChoices: []
    property var splitLetters: []
    property int ruleIndex: -1
    property alias error: form.error
    signal submitted(var rule, int index)

    modal: true
    focus: true
    anchors.centerIn: Overlay.overlay
    width: Math.min(form.implicitWidth, Overlay.overlay ? Overlay.overlay.width - 40 : form.implicitWidth)
    height: Math.min(form.implicitHeight, Overlay.overlay ? Overlay.overlay.height - 40 : form.implicitHeight)
    padding: 0
    closePolicy: Popup.CloseOnEscape
    background: Item {}

    contentItem: RuleDialogForm {
        id: form
        editing: dlg.ruleIndex >= 0
        tagNames: dlg.tagNames
        testNames: dlg.testNames
        conditionChoices: dlg.conditionChoices
        splitLetters: dlg.splitLetters

        cancelButton.onClicked: dlg.close()
        okButton.onClicked: dlg.submit()
    }

    function checked(repeater) {
        var out = []
        for (var i = 0; i < repeater.count; i++)
            if (repeater.itemAt(i).checked)
                out.push(repeater.itemAt(i).itemId)
        return out
    }

    function setChecked(repeater, names) {
        for (var i = 0; i < repeater.count; i++)
            repeater.itemAt(i).checked = names.indexOf(repeater.itemAt(i).itemId) >= 0
    }

    function openFor(values, index) {
        ruleIndex = index
        form.error = ""
        form.kindCombo.currentIndex = values.kind === "test" ? 1 : 0
        // valueCombo's model follows kindCombo, so pick the value after the kind is set
        var i = form.valueCombo.find(values.value)
        form.valueCombo.currentIndex = i >= 0 ? i : 0
        form.allCheck.checked = values.all
        setChecked(form.conditionRepeater, values.conditions)
        setChecked(form.splitRepeater, values.splits)
        open()
    }

    function submit() {
        submitted({
            kind: form.kindCombo.currentIndex === 0 ? "tag" : "test",
            value: form.valueCombo.currentText,
            all: form.allCheck.checked,
            conditions: checked(form.conditionRepeater),
            splits: checked(form.splitRepeater)
        }, ruleIndex)
    }
}
