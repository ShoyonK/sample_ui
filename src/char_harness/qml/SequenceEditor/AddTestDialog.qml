import QtQuick 2.15
import QtQuick.Controls 2.15

// Modal wrapper around AddTestDialogForm. Emits `submitted`; the caller decides
// whether to close (it stays open and shows `error` if the add fails).
Popup {
    id: dlg
    property var tagNames: []
    property var instances: []
    property string workspaceRoot: ""
    property alias error: form.error
    signal submitted(string name, string tag, string description)

    modal: true
    focus: true
    anchors.centerIn: Overlay.overlay
    width: Math.min(form.implicitWidth, Overlay.overlay ? Overlay.overlay.width - 40 : form.implicitWidth)
    height: Math.min(form.implicitHeight, Overlay.overlay ? Overlay.overlay.height - 40 : form.implicitHeight)
    padding: 0
    closePolicy: Popup.CloseOnEscape
    background: Item {}

    contentItem: AddTestDialogForm {
        id: form
        tagNames: dlg.tagNames
        instances: dlg.instances
        workspaceRoot: dlg.workspaceRoot

        cancelButton.onClicked: dlg.close()
        okButton.onClicked: dlg.submit()
    }

    function submit() {
        var tag = form.tagCombo.editText !== "" ? form.tagCombo.editText : form.tagCombo.currentText
        dlg.submitted(form.instanceCombo.currentText, tag, form.descriptionField.text)
    }

    onOpened: {
        form.error = ""
        form.instanceCombo.currentIndex = instances.length > 0 ? 0 : -1
        form.descriptionField.text = ""
        form.tagCombo.currentIndex = tagNames.length > 0 ? 0 : -1
        form.tagCombo.editText = tagNames.length > 0 ? tagNames[0] : ""
        form.instanceCombo.forceActiveFocus()
    }
}
