import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// Text prompts: action names, formulas, sequence names. Fields come from PromptRequest.
ModalDialog {
    id: dialog
    objectName: "promptDialog"
    readonly property var vm: app.dialogs
    readonly property var req: vm.prompt
    property var values: ({})

    shown: req.title !== undefined
    dialogWidth: 440
    // The defaults are taken when a new prompt comes, not on opened: that fires after the 120 ms fade-in, and
    // replaced what was typed during it, so the old default was submitted while the typed text showed.
    onReqChanged: {
        var v = {}
        var fields = req.fields || []
        for (var i = 0; i < fields.length; i++) v[fields[i].key] = fields[i].value
        values = v
    }

    function submit() {
        vm.submitPrompt(values)
    }

    contentItem: ColumnLayout {
        spacing: Theme.s3
        DialogHeader {
            title: dialog.req.title || ""
            message: dialog.req.message || ""
            iconName: "edit"
            tone: "info"
        }
        Repeater {
            model: dialog.req.fields || []
            delegate: ColumnLayout {
                spacing: Theme.s1
                Layout.fillWidth: true
                Layout.leftMargin: 20
                Layout.rightMargin: 20
                Text { text: modelData.label; font.pixelSize: Theme.fontXs; color: Theme.textMuted }
                AppComboBox {
                    visible: modelData.options && modelData.options.length > 0
                    objectName: "promptChoice_" + modelData.key
                    accessibleName: modelData.label
                    Layout.fillWidth: true
                    implicitHeight: 28
                    font.pixelSize: Theme.fontSm
                    model: modelData.options || []
                    currentIndex: Math.max(0, (modelData.options || []).indexOf(modelData.value))
                    onActivated: dialog.values[modelData.key] = currentText
                }
                AppTextField {
                    visible: !(modelData.options && modelData.options.length > 0)
                    objectName: "promptField_" + modelData.key
                    Layout.fillWidth: true
                    mono: modelData.key === "expr"
                    text: modelData.value
                    placeholderText: modelData.placeholder
                    focus: index === 0
                    onTextChanged: dialog.values[modelData.key] = text
                    onAccepted: dialog.submit()
                }
            }
        }
        DialogButtons {
            Item { Layout.fillWidth: true }
            AppButton { objectName: "promptCancelButton"; text: "Cancel"; onClicked: dialog.vm.cancelPrompt() }
            AppButton {
                objectName: "promptSubmitButton"
                text: dialog.req.confirmText || "Save"
                variant: "primary"
                onClicked: dialog.submit()
            }
        }
    }
}
