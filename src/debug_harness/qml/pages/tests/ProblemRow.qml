import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// One problem under the editor: errors in red, warnings in amber. Clicking one with a line goes to it
// (the list's lineChosen).
AbstractButton {
    id: row
    objectName: "problem_" + index
    readonly property bool error: model.severity === "error"
    implicitHeight: label.implicitHeight + 4
    enabled: model.line > 0
    hoverEnabled: true
    text: (model.line > 0 ? "Line " + model.line + ": " : "") + model.message
    Accessible.name: text
    onClicked: row.ListView.view.lineChosen(model.line)

    background: Rectangle {
        radius: Theme.radiusSm
        color: row.hovered ? Theme.surface2 : "transparent"
        border.width: row.visualFocus ? 2 : 0
        border.color: Theme.focusRing
    }
    contentItem: Row {
        spacing: 6
        Icon {
            anchors.verticalCenter: label.verticalCenter
            name: row.error ? "error" : "warning"
            size: 12
            color: row.error ? Theme.dangerFg : Theme.warnFg
        }
        Text {
            id: label
            width: row.width - x
            text: row.text
            wrapMode: Text.WordWrap
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontXs
            font.underline: row.hovered && row.enabled
            color: row.error ? Theme.dangerFg : Theme.warnFg
        }
    }
}
