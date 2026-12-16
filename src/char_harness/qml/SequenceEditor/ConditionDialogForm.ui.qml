import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Components 1.0
import SequenceEditor 1.0

Rectangle {
    id: root
    implicitWidth: 520
    implicitHeight: col.implicitHeight + 32
    radius: 10
    color: Theme.surface
    border.color: Theme.border

    property bool editing: false
    property bool editingSweep: false   // editing an existing sweep (tabs hidden, sweep fields shown)
    property string error: ""
    // Sweep mode adds one condition per temperature from start to end (add only, not edit)
    readonly property bool sweep: editing ? editingSweep : modeBar.currentIndex === 1
    // Sweep preview: title is the count (or what's wrong), temps the full list (wraps)
    property bool sweepOk: true
    property string sweepTitle: "6 conditions"
    property string sweepTemps: "-40, -15, 10, 35, 60, 85 °C"
    // One field per overridable value (soak + every rail in the sequence): [{ key, label }]
    property var overrideFields: DesignData.overrideFields

    property alias modeBar: modeBar
    property alias nameField: nameField
    property alias tempField: tempField
    property alias startField: startField
    property alias endField: endField
    property alias stepField: stepField
    property alias prefixField: prefixField
    property alias overrideRepeater: overrideRepeater
    property alias cancelButton: cancelButton
    property alias okButton: okButton

    ColumnLayout {
        id: col
        // top/left/right only: the dialog's height follows this column, not the other way round
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 16
        spacing: 10

        Text {
            text: root.editing ? (root.editingSweep ? "Edit sweep" : "Edit condition") : "Add condition"
            font.pixelSize: Theme.fontHeading
            font.bold: true
            color: Theme.text
        }

        // Segmented switch: selected mode is the highlighted one
        TabBar {
            id: modeBar
            visible: !root.editing
            Layout.fillWidth: true
            spacing: 4
            padding: 3
            background: Rectangle { radius: 8; color: Theme.panel; border.color: Theme.border }

            TabButton {
                id: singleTab
                text: "Single condition"
                font.pixelSize: Theme.fontBody
                implicitHeight: Theme.controlHeight
                contentItem: Text {
                    text: singleTab.text
                    font: singleTab.font
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    color: singleTab.checked ? Theme.accentText : Theme.textSecondary
                }
                background: Rectangle {
                    radius: 6
                    color: singleTab.checked ? Theme.selectBg : (singleTab.hovered ? Theme.surface : "transparent")
                    border.color: singleTab.checked ? Theme.selectBorder : "transparent"
                }
            }
            TabButton {
                id: sweepTab
                text: "Temperature sweep"
                font.pixelSize: Theme.fontBody
                implicitHeight: Theme.controlHeight
                contentItem: Text {
                    text: sweepTab.text
                    font: sweepTab.font
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    color: sweepTab.checked ? Theme.accentText : Theme.textSecondary
                }
                background: Rectangle {
                    radius: 6
                    color: sweepTab.checked ? Theme.selectBg : (sweepTab.hovered ? Theme.surface : "transparent")
                    border.color: sweepTab.checked ? Theme.selectBorder : "transparent"
                }
            }
        }

        // ---- single condition
        GridLayout {
            visible: !root.sweep
            Layout.fillWidth: true
            columns: 2
            columnSpacing: 12
            rowSpacing: 4

            Text { text: "Temperature (°C)"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
            Text { text: "Name (optional)"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
            AppTextField {
                id: tempField
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                placeholderText: "-40"
                selectByMouse: true
            }
            AppTextField {
                id: nameField
                Layout.fillWidth: true
                Layout.preferredWidth: 2
                placeholderText: "Optional — auto-named, e.g. 85C"
                selectByMouse: true
                font.family: Theme.mono
            }
        }

        // ---- temperature sweep
        GridLayout {
            visible: root.sweep
            Layout.fillWidth: true
            columns: 4
            columnSpacing: 12
            rowSpacing: 4

            Text { text: "Start (°C)"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
            Text { text: "End (°C)"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
            Text { text: "Step (°C)"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
            Text { text: "Name prefix (optional)"; font.pixelSize: Theme.fontBody; color: Theme.textSecondary }
            AppTextField {
                id: startField
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                placeholderText: "-40"
                selectByMouse: true
            }
            AppTextField {
                id: endField
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                placeholderText: "85"
                selectByMouse: true
            }
            AppTextField {
                id: stepField
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                placeholderText: "25"
                selectByMouse: true
            }
            AppTextField {
                id: prefixField
                Layout.fillWidth: true
                Layout.preferredWidth: 2
                placeholderText: "Optional, e.g. lowio"
                selectByMouse: true
                font.family: Theme.mono
            }
        }

        Rectangle {
            visible: root.sweep
            Layout.fillWidth: true
            implicitHeight: previewCol.implicitHeight + 16
            radius: 6
            color: root.sweepOk ? Theme.panel : Theme.errBg

            Column {
                id: previewCol
                x: 10
                y: 8
                width: parent.width - 20
                spacing: 2

                Text {
                    width: parent.width
                    text: root.sweepTitle
                    wrapMode: Text.WordWrap
                    font.pixelSize: Theme.fontBody
                    font.bold: root.sweepOk && root.sweepTemps !== ""
                    color: root.sweepOk ? Theme.text : Theme.errText
                }
                // every temperature, wrapped onto as many lines as needed
                Text {
                    visible: root.sweepTemps !== ""
                    width: parent.width
                    text: root.sweepTemps
                    wrapMode: Text.WordWrap
                    lineHeight: 1.15
                    font.pixelSize: Theme.fontBody
                    color: Theme.textSecondary
                }
            }
        }

        Text {
            Layout.topMargin: 6
            Layout.fillWidth: true
            elide: Text.ElideRight
            text: root.sweep ? "Overrides for every condition in the sweep — blank uses the default"
                             : "Overrides — leave blank to use the sequence default"
            font.pixelSize: Theme.fontBody
            color: Theme.textSecondary
        }

        GridLayout {
            Layout.fillWidth: true
            columns: 4
            columnSpacing: 10
            rowSpacing: 8

            Repeater {
                id: overrideRepeater
                model: root.overrideFields

                ColumnLayout {
                    property string key: modelData.key
                    property alias text: field.text
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    spacing: 2

                    Text {
                        Layout.fillWidth: true
                        text: modelData.label
                        elide: Text.ElideRight
                        font.pixelSize: Theme.fontSmall
                        color: Theme.textMuted
                    }
                    AppTextField {
                        id: field
                        Layout.fillWidth: true
                        placeholderText: "default"
                        selectByMouse: true
                    }
                }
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
            Btn { id: okButton; text: root.editing ? (root.editingSweep ? "Save sweep" : "Save condition") : (root.sweep ? "Add sweep" : "Add condition"); primary: true }
        }
    }
}
