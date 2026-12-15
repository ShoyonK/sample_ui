import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// A module the run's test code imported: its name, where it is, and whether it's in the reload folders.
Item {
    implicitHeight: content.implicitHeight + Theme.s1

    ColumnLayout {
        id: content
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.rightMargin: Theme.s3     // clear of the scroll bar
        spacing: 0
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.s2
            Text {
                Layout.fillWidth: true
                text: model.name
                wrapMode: Text.Wrap     // names and paths are never cut short
                font.family: Theme.fontMono
                font.pixelSize: Theme.fontSm
                color: Theme.textPrimary
            }
            Chip {
                text: model.inReload ? "Reload folder" : "Not reloaded"
                tone: model.inReload ? "info" : "mute"
            }
        }
        Text {
            Layout.fillWidth: true
            text: model.source
            wrapMode: Text.Wrap     // names and paths are never cut short
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontXs
            color: Theme.textMuted
        }
    }
}
