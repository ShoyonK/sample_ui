import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Components 1.0
import SequenceEditor 1.0
import BenchKit.Theme 1.0 as Kit

Rectangle {
    id: root
    implicitWidth: 1600
    implicitHeight: Math.round(56 * Theme.fontScale)
    color: Theme.toolbar

    property string sequenceName: DesignData.sequenceName
    property bool dirty: DesignData.dirty
    property string statusText: DesignData.statusText
    property bool hasErrors: DesignData.hasErrors
    property bool darkMode: false

    property alias newButton: newButton
    property alias openButton: openButton
    property alias importButton: importButton
    property alias exportButton: exportButton
    property alias xmlButton: xmlButton
    property alias dryRunButton: dryRunButton
    property alias saveButton: saveButton
    property alias statusPill: statusPill
    property alias statusArea: statusArea
    property alias themeButton: themeButton

    Rectangle {
        anchors.bottom: parent.bottom
        width: parent.width
        height: 1
        color: Theme.border
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 14
        anchors.rightMargin: 14
        spacing: 8

        Column {
            Layout.rightMargin: 18
            Text {
                text: root.sequenceName
                font.pixelSize: Theme.fontHeading
                font.bold: true
                color: Theme.text
            }
            Text {
                text: root.dirty ? "unsaved changes" : "saved"
                font.pixelSize: Theme.fontSmall
                color: Theme.textMuted
            }
        }

        Btn { id: newButton; text: "New" }
        Btn { id: openButton; text: "Open…" }
        Rectangle { width: 1; height: 24; color: Theme.border }
        Btn { id: importButton; text: "⤒ Import xlsx" }
        Btn { id: exportButton; text: "⤓ Export xlsx" }
        Btn { id: xmlButton; text: "‹/› View XML" }

        Item { Layout.fillWidth: true }

        // Click to see the validation details
        Pill {
            id: statusPill
            text: root.statusText + "  ▾"
            implicitHeight: Theme.controlHeight
            color: root.hasErrors ? Theme.errBg : Theme.okBg
            fg: root.hasErrors ? Theme.errText : Theme.okText
            border.color: statusArea.containsMouse ? (root.hasErrors ? Theme.errText : Theme.okText) : "transparent"

            MouseArea {
                id: statusArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
            }
        }
        Btn { id: dryRunButton; text: "▶ Dry run" }
        Btn { id: saveButton; text: "Save"; primary: true }
        IconButton {
            id: themeButton
            objectName: "themeButton"
            iconName: root.darkMode ? "sun" : "moon"
            iconSize: 16
            iconColor: root.darkMode ? Kit.Theme.sunIcon : Kit.Theme.moonIcon
            iconHoverColor: iconColor
            tip: "Toggle dark mode"
        }
    }
}
