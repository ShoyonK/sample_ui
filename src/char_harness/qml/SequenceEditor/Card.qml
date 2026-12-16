import QtQuick 2.15
import QtQuick.Layouts 1.15
import SequenceEditor 1.0

// White panel with a title row. Children go into the body column;
// items in `actions` sit at the right of the title.
Rectangle {
    id: root
    property string title: "Card"
    property string subtitle: ""
    default property alias content: body.data
    property alias actions: actionsRow.data

    color: Theme.surface
    radius: Theme.radius
    border.color: Theme.border
    clip: true
    implicitWidth: 400
    implicitHeight: col.implicitHeight + 24

    ColumnLayout {
        id: col
        anchors.fill: parent
        anchors.margins: 12
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Text { text: root.title; font.pixelSize: Theme.fontEmph; font.bold: true; color: Theme.text }
            Text {
                visible: root.subtitle !== ""
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignRight
                elide: Text.ElideRight
                text: root.subtitle
                font.pixelSize: Theme.fontSmall
                color: Theme.textMuted
            }
            Item { visible: root.subtitle === ""; Layout.fillWidth: true }
            Row { id: actionsRow; spacing: 6 }
        }

        ColumnLayout {
            id: body
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 8
        }
    }
}
