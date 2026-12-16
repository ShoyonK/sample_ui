import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Components 1.0
import SequenceEditor 1.0

Card {
    id: root
    width: 540
    title: "Defaults"
    subtitle: "apply to every condition · click a value to edit"

    property var defaults: DesignData.defaults
    property string releaseDir: DesignData.releaseDir
    property alias releaseField: releaseField
    property alias browseReleaseButton: browseReleaseButton

    GridLayout {
        Layout.fillWidth: true
        columns: 2
        columnSpacing: 28
        rowSpacing: 4

        Repeater {
            model: root.defaults
            DefaultField {
                Layout.fillWidth: true
                panel: root
                key: modelData.key
                label: modelData.label
                value: modelData.value
                unit: modelData.unit
            }
        }
    }

    // Where the runner finds the test instances (the XML's Conditions/release_dir)
    RowLayout {
        Layout.fillWidth: true
        Layout.topMargin: 6
        spacing: 8

        Text {
            text: "Release folder"
            font.pixelSize: Theme.fontBody
            color: Theme.textMuted
        }
        AppTextField {
            id: releaseField
            objectName: "releaseField"
            Layout.fillWidth: true
            text: root.releaseDir
            placeholderText: "Folder with the test instances"
            font.pixelSize: Theme.fontBody
            font.family: Theme.mono
            selectByMouse: true
            wrapMode: TextInput.WrapAnywhere
        }
        Btn {
            id: browseReleaseButton
            text: "Browse…"
            small: true
        }
    }
}
