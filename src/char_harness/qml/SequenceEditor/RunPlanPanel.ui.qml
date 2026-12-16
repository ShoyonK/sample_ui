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

        Column {
            id: planCol
            width: planFlick.width - 10

            Repeater {
                model: root.runPlan
                Item {
                    width: planCol.width
                    implicitHeight: Math.max(stepText.implicitHeight, tempCol.implicitHeight) + 14

                    Rectangle { width: parent.width; height: 1; color: Theme.divider }

                    Column {
                        id: tempCol
                        x: 0
                        y: 7
                        width: Math.round(62 * Theme.fontScale)
                        Text { text: modelData.temp; font.pixelSize: Theme.fontBody; font.bold: true; color: Theme.text }
                        Text { text: modelData.step; font.pixelSize: Theme.fontTiny; color: Theme.textMuted }
                    }
                    Text {
                        id: stepText
                        x: Math.round(74 * Theme.fontScale)
                        y: 7
                        width: parent.width - Math.round(74 * Theme.fontScale)
                        text: modelData.text
                        wrapMode: Text.WordWrap
                        font.pixelSize: Theme.fontBody
                        color: Theme.text
                    }
                }
            }
        }
    }
}
