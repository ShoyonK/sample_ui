import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Components 1.0
import SequenceEditor 1.0

Item {
    id: root
    implicitWidth: 120
    implicitHeight: Math.round(28 * Theme.fontScale)

    property var panel: null
    property string key: "VDD_IO"
    property string label: "VDD_IO"
    property string value: "3.3"
    property string unit: "V"
    property alias field: field

    RowLayout {
        anchors.fill: parent
        spacing: 4

        Text {
            text: root.label
            font.pixelSize: Theme.fontBody
            color: Theme.textMuted
            Layout.fillWidth: true
        }
        AppTextField {
            id: field
            text: root.value
            Layout.preferredWidth: Math.round(64 * Theme.fontScale)
            Layout.preferredHeight: Theme.smallControlHeight
            horizontalAlignment: Text.AlignRight
            font.pixelSize: Theme.fontBody
            font.family: Theme.mono
            selectByMouse: true
            leftPadding: 4
            rightPadding: 4
            topPadding: 2
            bottomPadding: 2
            background: Rectangle {
                radius: 4
                color: field.activeFocus ? Theme.surface : "transparent"
                border.color: field.activeFocus ? Theme.selectBorder : Theme.divider
            }
        }
        Text {
            text: root.unit
            font.pixelSize: Theme.fontBody
            font.family: Theme.mono
            color: Theme.text
            Layout.preferredWidth: 10
        }
    }
}
