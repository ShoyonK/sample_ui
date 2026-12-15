import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// One problem the station found in the plan, with where it is. Errors keep the plan from starting.
RowLayout {
    spacing: Theme.s2

    Chip {
        Layout.alignment: Qt.AlignTop
        text: model.severity === "error" ? "Error" : model.severity === "warning" ? "Warning" : "Note"
        tone: model.severity === "error" ? "danger" : model.severity === "warning" ? "warn" : "mute"
    }
    ColumnLayout {
        Layout.fillWidth: true
        spacing: 0
        Text {
            Layout.fillWidth: true
            text: model.message
            wrapMode: Text.Wrap
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontSm
            color: Theme.textPrimary
        }
        Text {
            Layout.fillWidth: true
            text: model.path
            wrapMode: Text.Wrap     // names and paths are never cut short
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontXs
            color: Theme.textMuted
        }
    }
}
