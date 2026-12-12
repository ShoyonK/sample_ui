import QtQuick 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

Rectangle {
    id: row
    signal activated()

    objectName: "sequence_" + model.name
    width: ListView.view ? ListView.view.width : 280
    height: 52
    color: Theme.rowColor(model.selected, hover.hovered)
    HoverHandler { id: hover }
    TapHandler { onTapped: row.activated() }

    Column {
        anchors.left: parent.left
        anchors.leftMargin: Theme.s3
        anchors.right: runningChip.visible ? runningChip.left : parent.right
        anchors.rightMargin: Theme.s2
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2
        Text {
            width: parent.width
            elide: Text.ElideRight
            text: model.name
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontMd
            font.weight: Font.DemiBold
            color: Theme.textPrimary
        }
        Text {
            width: parent.width
            elide: Text.ElideRight
            text: model.detail
            font.pixelSize: Theme.fontXs
            color: Theme.textMuted
        }
    }

    Chip {
        id: runningChip
        objectName: "sequenceRunning_" + model.name
        anchors.right: parent.right
        anchors.rightMargin: Theme.s3
        anchors.verticalCenter: parent.verticalCenter
        visible: model.running === true
        text: "Running"
        tone: "info"
    }

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 1
        color: Theme.border
    }
}
