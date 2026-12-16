import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import SequenceEditor 1.0

Card {
    id: root
    width: 560
    height: 360
    title: "Run plan"
    subtitle: "grouped by chamber temperature"

    property int runCount: DesignData.runCount
    property int tempChanges: DesignData.tempChanges
    property string duration: DesignData.duration
    property var runPlan: DesignData.runPlan

    RowLayout {
        Layout.fillWidth: true
        spacing: 8

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: Math.round(58 * Theme.fontScale)
            radius: 8
            color: Theme.panel
            Column {
                anchors.left: parent.left
                anchors.leftMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - 24
                Text { text: "Test runs"; width: parent.width; elide: Text.ElideRight; font.pixelSize: Theme.fontSmall; color: Theme.textMuted }
                Text { text: root.runCount; width: parent.width; height: Math.round(Theme.fontMetric * 1.3); fontSizeMode: Text.HorizontalFit; minimumPixelSize: Theme.fontBody; font.pixelSize: Theme.fontMetric; font.bold: true; color: Theme.text }
            }
        }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: Math.round(58 * Theme.fontScale)
            radius: 8
            color: Theme.panel
            Column {
                anchors.left: parent.left
                anchors.leftMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - 24
                Text { text: "Temp changes"; width: parent.width; elide: Text.ElideRight; font.pixelSize: Theme.fontSmall; color: Theme.textMuted }
                Text { text: root.tempChanges; width: parent.width; height: Math.round(Theme.fontMetric * 1.3); fontSizeMode: Text.HorizontalFit; minimumPixelSize: Theme.fontBody; font.pixelSize: Theme.fontMetric; font.bold: true; color: Theme.text }
            }
        }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: Math.round(58 * Theme.fontScale)
            radius: 8
            color: Theme.panel
            Column {
                anchors.left: parent.left
                anchors.leftMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - 24
                Text { text: "Est. duration"; width: parent.width; elide: Text.ElideRight; font.pixelSize: Theme.fontSmall; color: Theme.textMuted }
                Text { text: root.duration; width: parent.width; height: Math.round(Theme.fontMetric * 1.3); fontSizeMode: Text.HorizontalFit; minimumPixelSize: Theme.fontBody; font.pixelSize: Theme.fontMetric; font.bold: true; color: Theme.text }
            }
        }
    }

    Flickable {
        id: planFlick
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 40
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        contentWidth: width
        contentHeight: planCol.implicitHeight

        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        // Laid out like the coverage table: a header strip per chamber temperature, then one row per test
        // with its XML instance name (wrapped, never elided) and its tag.
        Column {
            id: planCol
            width: planFlick.width - 10
            spacing: 8

            Repeater {
                model: root.runPlan
                Column {
                    id: stepCol
                    width: planCol.width
                    readonly property var step: modelData

                    Rectangle {
                        width: parent.width
                        height: Math.round(30 * Theme.fontScale)
                        radius: Theme.radiusSmall
                        color: Theme.headerRow
                        Text {
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            anchors.verticalCenter: parent.verticalCenter
                            text: stepCol.step.temp
                            font.pixelSize: Theme.fontBody
                            font.bold: true
                            color: Theme.text
                        }
                        Text {
                            anchors.right: parent.right
                            anchors.rightMargin: 10
                            anchors.verticalCenter: parent.verticalCenter
                            text: stepCol.step.step + " · " + stepCol.step.runs + (stepCol.step.runs === 1 ? " run" : " runs")
                            font.pixelSize: Theme.fontSmall
                            color: Theme.textMuted
                        }
                    }

                    Repeater {
                        model: stepCol.step.conditions
                        Column {
                            id: condCol
                            width: stepCol.width
                            readonly property var cond: modelData

                            Text {
                                leftPadding: 10
                                topPadding: 6
                                bottomPadding: 2
                                width: parent.width
                                wrapMode: Text.Wrap
                                text: "at " + condCol.cond.label
                                font.pixelSize: Theme.fontSmall
                                font.bold: true
                                color: Theme.condText
                            }

                            Repeater {
                                model: condCol.cond.tests
                                Item {
                                    width: condCol.width
                                    implicitHeight: Math.max(Math.round(28 * Theme.fontScale), nameText.implicitHeight + 10)

                                    InstanceName {
                                        id: nameText
                                        x: 10
                                        width: parent.width - Theme.tagCol - 20
                                        anchors.verticalCenter: parent.verticalCenter
                                        name: modelData.name
                                    }
                                    Text {
                                        x: parent.width - Theme.tagCol
                                        width: Theme.tagCol
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: modelData.tag
                                        elide: Text.ElideRight
                                        font.pixelSize: Theme.fontSmall
                                        color: Theme.textMuted
                                    }
                                    Rectangle {
                                        anchors.bottom: parent.bottom
                                        width: parent.width
                                        height: 1
                                        color: Theme.divider
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
