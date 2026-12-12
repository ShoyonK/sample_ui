import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// One power rail: its voltage, current limit and whether it's on, each problem below the field (H-CFG-2).
ColumnLayout {
    id: row
    spacing: 2
    readonly property var vm: app.setup

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.s2

        Text {
            Layout.fillWidth: true
            Layout.preferredWidth: 140
            text: model.name
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontSm
            color: Theme.textPrimary
        }
        Text {
            Layout.fillWidth: true
            Layout.preferredWidth: 80
            text: model.channel
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontSm
            color: Theme.textMuted
        }
        AppTextField {
            objectName: "railVoltage_" + model.name
            Layout.fillWidth: true
            Layout.preferredWidth: 100
            mono: true
            placeholderText: model.name + " voltage"
            value: model.voltage
            invalid: model.voltageError !== ""
            onTextEdited: {
                row.vm.setRailVoltage(index, text)
                edited = false
            }
        }
        AppTextField {
            objectName: "railCurrent_" + model.name
            Layout.fillWidth: true
            Layout.preferredWidth: 100
            mono: true
            placeholderText: model.name + " current limit"
            value: model.current
            invalid: model.currentError !== ""
            onTextEdited: {
                row.vm.setRailCurrent(index, text)
                edited = false
            }
        }
        Item {
            Layout.fillWidth: true
            Layout.preferredWidth: 40
            implicitHeight: enabledBox.implicitHeight
            AppCheckBox {
                id: enabledBox
                objectName: "railEnabled_" + model.name
                accessibleName: model.name + " on"
                checked: model.enabled
                onToggled: row.vm.setRailEnabled(index, checked)
            }
        }
    }
    Text {
        Layout.fillWidth: true
        visible: text !== ""
        text: [model.voltageError, model.currentError].filter(function (e) { return e !== "" }).join(" · ")
        font.family: Theme.fontUi
        font.pixelSize: Theme.fontXs
        color: Theme.dangerFg
        wrapMode: Text.WordWrap
    }
}
