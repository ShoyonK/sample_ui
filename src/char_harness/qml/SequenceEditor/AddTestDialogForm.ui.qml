import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Components 1.0
import SequenceEditor 1.0

Rectangle {
    id: root
    implicitWidth: 560
    implicitHeight: col.implicitHeight + 32
    radius: 10
    color: Theme.surface
    border.color: Theme.border

    property var tagNames: DesignData.tagNames
    // [{ name, testClass, description }]: the workspace's instances not yet in the sequence
    property var instances: DesignData.instanceChoices
    property string workspaceRoot: DesignData.workspaceRoot
    property string error: ""

    property alias instanceCombo: instanceCombo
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

        Text { text: "Test instance"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
        AppComboBox {
            id: instanceCombo
            objectName: "instanceCombo"
            Layout.fillWidth: true
            model: root.instances
            textRole: "name"
            accessibleName: "Test instance"
        }
        // the chosen instance's class and description, and where the workspace is. It wraps at the dialog's design
        // width, not its current one: the popup sizes itself from this height, so it mustn't depend on that size
        Text {
            id: instanceInfo
            Layout.preferredWidth: root.implicitWidth - 32
            wrapMode: Text.WrapAnywhere
            text: (root.instances.length === 0
                   ? "Every instance in the workspace is already in the sequence."
                   : instanceCombo.currentIndex >= 0
                     ? root.instances[instanceCombo.currentIndex].testClass + " · "
                       + root.instances[instanceCombo.currentIndex].description
                     : "")
                  + (root.workspaceRoot !== "" ? "\nWorkspace: " + root.workspaceRoot : "")
            font.pixelSize: Theme.fontSmall
            color: Theme.textMuted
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

        Text { text: "Description (optional; the instance's own if blank)"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
        AppTextField {
            id: descriptionField
            Layout.fillWidth: true
            placeholderText: instanceCombo.currentIndex >= 0 ? root.instances[instanceCombo.currentIndex].description : ""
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
