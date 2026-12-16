import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Components 1.0
import SequenceEditor 1.0

// One editable test property in the Cell settings panel.
// Amber = overridden for this cell (↺ resets to the test default).
// Hover the field to see the test default and the expected type.
Item {
    id: root
    implicitWidth: 520
    implicitHeight: field.implicitHeight + 6

    property var panel: null
    property string name: "DC_meas_AvgNum"
    property string key: "MEAS_SETTINGS.DC_meas_AvgNum"   // SECTION.name: what the backend calls it
    property string value: "[3.3, 3.4, 3.3]"
    property bool overridden: true
    property bool mixed: false
    property string hint: "default 20 · Int32"

    property alias field: field
    property alias resetArea: resetArea

    RowLayout {
        anchors.fill: parent
        anchors.topMargin: 3
        anchors.bottomMargin: 3
        spacing: 8

        Text {
            Layout.preferredWidth: Math.round(140 * Theme.fontScale)
            Layout.maximumWidth: Math.round(140 * Theme.fontScale)
            text: root.name
            elide: Text.ElideRight
            font.pixelSize: Theme.fontSmall
            font.family: Theme.mono
            color: root.overridden ? Theme.warnText : Theme.textSecondary
        }

        AppTextField {
            id: field
            Layout.fillWidth: true
            text: root.value
            placeholderText: root.mixed ? "mixed — type to set all" : ""
            selectByMouse: true
            hoverEnabled: true
            font.pixelSize: Theme.fontSmall
            font.family: Theme.mono
            color: root.overridden ? Theme.warnText : Theme.text
            ToolTip.visible: hovered && root.hint !== ""
            ToolTip.delay: 400
            ToolTip.text: root.hint
            background: Rectangle {
                radius: 4
                color: root.overridden ? Theme.warnBg : Theme.surface
                border.color: field.activeFocus ? Theme.selectBorder
                                                : (root.overridden ? Theme.warnBorder : Theme.border)
            }
        }

        Text {
            text: "↺"
            opacity: root.overridden ? 1 : 0
            font.pixelSize: Theme.fontEmph
            color: resetArea.containsMouse ? Theme.accentText : Theme.textMuted
            Layout.preferredWidth: Math.round(16 * Theme.fontScale)

            MouseArea {
                id: resetArea
                anchors.fill: parent
                anchors.margins: -6
                enabled: root.overridden
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
            }
        }
    }
}
