import QtQuick 2.15
import QtQuick.Layouts 1.15
import SequenceEditor 1.0

Card {
    id: root
    width: 540
    title: "Conditions"

    property var conditions: DesignData.conditions
    property string selectedCondition: DesignData.selectedCondition
    property string selectedConditionLabel: DesignData.selectedConditionLabel
    property var conditionDetail: DesignData.conditionDetail

    property alias addButton: addButton
    property alias editButton: editButton
    property alias removeButton: removeButton
    property alias ungroupButton: ungroupButton
    property bool selectedIsSweep: false

    actions: [
        Btn { id: addButton; text: "+ Add condition"; small: true }
    ]

    GridLayout {
        Layout.fillWidth: true
        columns: 2
        columnSpacing: 8
        rowSpacing: 8

        Repeater {
            model: root.conditions
            ConditionCard {
                Layout.fillWidth: true
                Layout.fillHeight: true      // cards in the same row line up
                Layout.preferredWidth: 1     // two equal columns whatever the content
                panel: root
                name: modelData.name
                label: modelData.label
                isSweep: modelData.isSweep
                temp: modelData.temp
                overrides: modelData.overrides
                selected: modelData.selected
            }
        }
    }

    Rectangle {
        Layout.fillWidth: true
        visible: root.selectedCondition !== ""
        implicitHeight: detailCol.implicitHeight + 20
        radius: 8
        color: Theme.panel

        ColumnLayout {
            id: detailCol
            anchors.fill: parent
            anchors.margins: 10
            spacing: 4

            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: root.selectedConditionLabel
                    font.family: Theme.mono
                    font.bold: true
                    font.pixelSize: Theme.fontBody
                    color: Theme.text
                }
                Item { Layout.fillWidth: true }
                Btn { id: editButton; text: "Edit"; small: true }
                Btn { id: ungroupButton; text: "Ungroup"; small: true; visible: root.selectedIsSweep }
                Btn { id: removeButton; text: "Remove"; small: true; danger: true }
            }

            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 18
                rowSpacing: 3

                Repeater {
                    model: root.conditionDetail
                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: modelData.key
                            font.pixelSize: Theme.fontBody
                            color: Theme.text
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: modelData.value
                            font.pixelSize: Theme.fontBody
                            font.family: Theme.mono
                            color: modelData.override ? Theme.warnText : Theme.textMuted
                        }
                    }
                }
            }
        }
    }
}
