import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import SequenceEditor 1.0

Rectangle {
    id: root
    implicitWidth: 820
    implicitHeight: 640
    radius: 10
    color: Theme.surface
    border.color: Theme.border

    property string xml: DesignData.xml
    property alias xmlText: xmlText
    property alias copyButton: copyButton
    property alias closeButton: closeButton

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Text { text: "Generated XML"; font.pixelSize: Theme.fontTitle; font.bold: true; color: Theme.text }
            Text { text: "what the runner executes — never hand-edited"; font.pixelSize: Theme.fontSmall; color: Theme.textMuted }
            Item { Layout.fillWidth: true }
            Btn { id: copyButton; text: "Copy"; small: true }
            Btn { id: closeButton; text: "Close"; small: true }
        }

        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            TextArea {
                id: xmlText
                text: root.xml
                readOnly: true
                selectByMouse: true
                font.family: Theme.mono
                font.pixelSize: Theme.fontBody
                background: Rectangle { color: Theme.panel; radius: 6 }
            }
        }
    }
}
