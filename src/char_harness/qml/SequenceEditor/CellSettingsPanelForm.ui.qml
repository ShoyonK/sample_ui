import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Components 1.0
import SequenceEditor 1.0

// Settings for the selected coverage cell(s): one test's properties at one condition.
Card {
    id: root
    width: 640
    height: 520
    title: "Cell settings"

    // { empty, title, subtitle, idle, rowLabel, sections: [{ name, props: [{ name, key, value, mixed, overridden, hint }] }] }
    property var cellPanel: DesignData.cellPanel
    property string error: ""

    property alias scopeCombo: scopeCombo
    property alias clearButton: clearButton

    // where an edit goes: just the selected cell(s), or the selected test(s) at every condition
    actions: [
        AppComboBox {
            id: scopeCombo
            visible: !root.cellPanel.empty
            implicitHeight: Theme.smallControlHeight
            // never wider than ~45% of the panel, so the title row always fits
            implicitWidth: Math.min(Math.round(250 * Theme.fontScale), root.width * 0.45)
            font.pixelSize: Theme.fontSmall
            model: ["the selected cell(s)", root.cellPanel.rowLabel]
            displayText: "Apply to: " + currentText
        },
        Btn { id: clearButton; text: "Deselect"; small: true; visible: !root.cellPanel.empty }
    ]

    // ---- nothing selected
    Text {
        visible: root.cellPanel.empty
        Layout.fillWidth: true
        Layout.preferredWidth: 10   // wrap to the panel instead of widening it
        Layout.fillHeight: true
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        wrapMode: Text.WordWrap
        text: "Click a cell in Coverage to edit that test's settings at that condition.\nCtrl-click or Shift-click to edit several cells at once."
        font.pixelSize: Theme.fontBody
        color: Theme.textMuted
    }

    // ---- which cell(s)
    Text {
        visible: !root.cellPanel.empty
        Layout.fillWidth: true
        Layout.preferredWidth: 10
        wrapMode: Text.Wrap   // at spaces, and inside an instance name only where it must: never elide
        textFormat: Text.StyledText
        text: "<b>" + root.cellPanel.title + "</b>&nbsp;&nbsp;<font color='" + Theme.textMuted + "'>"
              + root.cellPanel.subtitle + "</font>"
        font.pixelSize: Theme.fontBody
        font.family: Theme.mono
        color: Theme.text
    }

    Rectangle {
        visible: !root.cellPanel.empty && root.cellPanel.idle !== ""
        Layout.fillWidth: true
        implicitHeight: idleText.implicitHeight + 12
        radius: 6
        color: Theme.warnBg

        Text {
            id: idleText
            x: 10
            y: 6
            width: parent.width - 20
            text: "⚠  " + root.cellPanel.idle
            wrapMode: Text.WrapAnywhere
            font.pixelSize: Theme.fontSmall
            color: Theme.warnText
        }
    }

    // ---- properties, grouped by section; scrolls when the panel is short
    Flickable {
        id: propFlick
        visible: !root.cellPanel.empty
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 60
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        contentWidth: width
        contentHeight: propCol.implicitHeight

        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        Column {
            id: propCol
            width: propFlick.width - 12
            spacing: 2

            Repeater {
                model: root.cellPanel.sections

                Column {
                    width: propCol.width
                    spacing: 0

                    Text {
                        topPadding: 6
                        bottomPadding: 2
                        text: modelData.name
                        font.pixelSize: Theme.fontTiny
                        font.bold: true
                        color: Theme.textMuted
                    }

                    Repeater {
                        model: modelData.props
                        PropertyRow {
                            width: propCol.width
                            panel: root
                            name: modelData.name
                            key: modelData.key
                            value: modelData.value
                            mixed: modelData.mixed
                            overridden: modelData.overridden
                            hint: modelData.hint
                        }
                    }
                }
            }
        }
    }

    Text {
        visible: root.error !== ""
        Layout.fillWidth: true
        text: root.error
        wrapMode: Text.Wrap
        font.pixelSize: Theme.fontSmall
        color: Theme.errText
    }
}
