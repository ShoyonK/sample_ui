import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Components 1.0
import SequenceEditor 1.0

Rectangle {
    id: root
    implicitWidth: 480
    implicitHeight: col.implicitHeight + 32
    radius: 10
    color: Theme.surface
    border.color: Theme.border

    property var tagNames: DesignData.tagNames
    property var testNames: DesignData.testNames
    // [{ id, label }]: id is stored in the rule, label is shown (temperature if unlabeled)
    property var conditionChoices: DesignData.conditionChoices
    property var splitLetters: DesignData.splitLetters
    property bool editing: false
    property string error: ""

    property alias kindCombo: kindCombo
    property alias valueCombo: valueCombo
    property alias allCheck: allCheck
    property alias conditionRepeater: conditionRepeater
    property alias splitRepeater: splitRepeater
    property alias cancelButton: cancelButton
    property alias okButton: okButton

    ColumnLayout {
        id: col
        // top and sides only: the dialog's height follows the column, so the column mustn't follow it back
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 16
        spacing: 10

        Text {
            text: root.editing ? "Edit rule" : "Add rule"
            font.pixelSize: Theme.fontHeading
            font.bold: true
            color: Theme.text
        }

        Text { text: "Applies to"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            AppComboBox {
                id: kindCombo
                Layout.preferredWidth: Math.round(180 * Theme.fontScale)
                model: ["Every test tagged", "One test"]
            }
            AppComboBox {
                id: valueCombo
                Layout.fillWidth: true
                model: kindCombo.currentIndex === 0 ? root.tagNames : root.testNames
            }
        }

        Text { text: "Runs at"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
        AppCheckBox {
            id: allCheck
            text: "All conditions (including ones added later)"
            checked: true
        }
        Flow {
            Layout.fillWidth: true
            spacing: 4
            enabled: !allCheck.checked
            opacity: allCheck.checked ? 0.4 : 1
            Repeater {
                id: conditionRepeater
                model: root.conditionChoices
                AppCheckBox { property string itemId: modelData.id; text: modelData.label }
            }
        }

        Text { text: "On splits"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
        Flow {
            Layout.fillWidth: true
            spacing: 4
            Repeater {
                id: splitRepeater
                model: root.splitLetters
                AppCheckBox { property string itemId: modelData; text: modelData; checked: index === 0 }
            }
        }

        Text {
            visible: root.error !== ""
            text: root.error
            font.pixelSize: Theme.fontBody
            color: Theme.errText
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 6
            Item { Layout.fillWidth: true }
            Btn { id: cancelButton; text: "Cancel" }
            Btn { id: okButton; text: root.editing ? "Save rule" : "Add rule"; primary: true }
        }
    }
}
