import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Components 1.0
import SequenceEditor 1.0

Rectangle {
    id: root
    implicitWidth: 440
    implicitHeight: col.implicitHeight + 32
    radius: 10
    color: Theme.surface
    border.color: Theme.border

    property var tagNames: DesignData.tagNames
    property string error: ""

    property alias nameField: nameField
    property alias tagCombo: tagCombo
    property alias descriptionField: descriptionField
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
            text: "Add test"
            font.pixelSize: Theme.fontHeading
            font.bold: true
            color: Theme.text
        }

        Text { text: "Test name"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
        AppTextField {
            id: nameField
            Layout.fillWidth: true
            placeholderText: "rx_sens_high_band"
            selectByMouse: true
            font.family: Theme.mono
        }

        Text { text: "Tag"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
        AppComboBox {
            id: tagCombo
            Layout.fillWidth: true
            editable: true
            model: root.tagNames
        }
        Text {
            text: "Pick an existing tag to inherit its rules, or type a new one."
            font.pixelSize: Theme.fontSmall
            color: Theme.textMuted
        }

        Text { text: "Description (optional)"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
        AppTextField {
            id: descriptionField
            Layout.fillWidth: true
            placeholderText: "RX sensitivity, high band"
            selectByMouse: true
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
            Btn { id: okButton; text: "Add test"; primary: true }
        }
    }
}
