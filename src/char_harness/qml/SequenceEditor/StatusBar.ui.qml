import QtQuick 2.15
import QtQuick.Layouts 1.15
import SequenceEditor 1.0

Rectangle {
    id: root
    implicitWidth: 1600
    implicitHeight: Math.round(26 * Theme.fontScale)
    color: Theme.surface

    property string filePath: DesignData.filePath
    property bool dirty: DesignData.dirty
    property string zoomText: "100%"
    property string startupInfo: DesignData.startupInfo   // "Started in 2.4 s (unpack 1.2 s · load 1.2 s)"

    Rectangle {
        width: parent.width
        height: 1
        color: Theme.border
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 14
        anchors.rightMargin: 14
        spacing: 18

        Text {
            text: "Sequence: " + root.filePath
            font.pixelSize: Theme.fontSmall
            color: Theme.textMuted
        }
        Text {
            text: "Schema v2"
            font.pixelSize: Theme.fontSmall
            color: Theme.textMuted
        }
        Item { Layout.fillWidth: true }
        Text {
            visible: root.startupInfo !== ""
            text: root.startupInfo
            font.pixelSize: Theme.fontSmall
            color: Theme.textFaint
        }
        Text {
            text: root.dirty ? "Unsaved — XML regenerates on save" : "Generated XML up to date"
            font.pixelSize: Theme.fontSmall
            color: Theme.textMuted
        }
        Text {
            text: root.zoomText
            font.family: Theme.mono
            font.pixelSize: Theme.fontSmall
            color: Theme.textMuted
        }
    }
}
