import QtQuick 2.15
import QtQuick.Controls 2.15

// Add or edit a condition, or add a temperature sweep.
// Call openFor(values, originalName); originalName "" means add (Single/Sweep tabs shown).
// Emits submitted(values, original) for a single condition and submittedSweep(values)
// for a sweep. Both value maps carry one entry per override field (blank = default).
// sweepInputsChanged asks the owner for a fresh preview (set sweepOk/Title/Temps in reply).
Popup {
    id: dlg
    property string original: ""
    property var overrideFields: []
    property alias error: form.error
    property alias sweepOk: form.sweepOk
    property alias sweepTitle: form.sweepTitle
    property alias sweepTemps: form.sweepTemps
    signal submitted(var values, string original)
    signal submittedSweep(var values, string original)
    signal sweepInputsChanged(string start, string end, string step)

    modal: true
    focus: true
    anchors.centerIn: Overlay.overlay
    width: Math.min(form.implicitWidth, Overlay.overlay ? Overlay.overlay.width - 40 : form.implicitWidth)
    height: Math.min(form.implicitHeight, Overlay.overlay ? Overlay.overlay.height - 40 : form.implicitHeight)
    padding: 0
    closePolicy: Popup.CloseOnEscape
    background: Item {}

    contentItem: ConditionDialogForm {
        id: form
        editing: dlg.original !== ""
        editingSweep: dlg.original.indexOf("sweep:") === 0
        overrideFields: dlg.overrideFields
        cancelButton.onClicked: dlg.close()
        okButton.onClicked: dlg.submit()
        tempField.onAccepted: dlg.submit()
        nameField.onAccepted: dlg.submit()
        prefixField.onAccepted: dlg.submit()
        startField.onTextChanged: dlg.requestPreview()
        endField.onTextChanged: dlg.requestPreview()
        stepField.onTextChanged: dlg.requestPreview()
        modeBar.onCurrentIndexChanged: {
            form.error = ""
            if (form.sweep) { dlg.requestPreview(); form.startField.forceActiveFocus() }
            else form.tempField.forceActiveFocus()
        }
    }

    function requestPreview() {
        sweepInputsChanged(form.startField.text, form.endField.text, form.stepField.text)
    }

    function overrideValues(values) {
        for (var i = 0; i < form.overrideRepeater.count; i++) {
            var item = form.overrideRepeater.itemAt(i)
            values[item.key] = item.text
        }
        return values
    }

    function openFor(values, originalName) {
        original = originalName
        form.error = ""
        form.modeBar.currentIndex = 0
        form.nameField.text = values.name !== undefined ? values.name : ""
        form.tempField.text = values.temp !== undefined ? values.temp : ""
        form.startField.text = values.start !== undefined ? values.start : ""
        form.endField.text = values.end !== undefined ? values.end : ""
        form.stepField.text = values.step !== undefined ? values.step : ""
        form.prefixField.text = values.prefix !== undefined ? values.prefix : ""
        for (var i = 0; i < form.overrideRepeater.count; i++) {
            var item = form.overrideRepeater.itemAt(i)
            item.text = values[item.key] !== undefined ? values[item.key] : ""
        }
        requestPreview()
        open()
        if (form.sweep) form.startField.forceActiveFocus()
        else form.tempField.forceActiveFocus()
    }

    function submit() {
        if (form.sweep) {
            submittedSweep(overrideValues({
                start: form.startField.text, end: form.endField.text,
                step: form.stepField.text, prefix: form.prefixField.text
            }), original)
        } else {
            submitted(overrideValues({ name: form.nameField.text, temp: form.tempField.text }), original)
        }
    }
}
