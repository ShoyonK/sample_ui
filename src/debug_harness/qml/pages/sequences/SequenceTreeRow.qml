import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// A folder opens and closes; an instance is picked for Add Selected, or unpicked (a check shows which).
AbstractButton {
    id: row
    objectName: "seqTree_" + model.key
    implicitHeight: Math.max(Math.max(26, Theme.px(26)), label.implicitHeight + 8)
    hoverEnabled: true
    Accessible.name: model.label
    Accessible.checkable: !model.folder
    Accessible.checked: !!model.picked
    onClicked: app.sequences.toggle(model.key)

    background: Rectangle {
        radius: Theme.radiusSm
        color: model.picked ? Theme.select : row.hovered ? Theme.surface2 : "transparent"
        border.width: row.visualFocus ? 2 : 0
        border.color: Theme.focusRing
    }
    contentItem: Row {
        leftPadding: model.depth * Theme.px(16) + 4
        spacing: 6
        Icon {
            anchors.verticalCenter: parent.verticalCenter
            name: model.folder ? (model.expanded ? "chevronDown" : "chevronRight") : (model.picked ? "check" : "box")
            size: 11
        }
        Text {
            id: label
            anchors.verticalCenter: parent.verticalCenter
            width: row.width - x - Theme.s2
            text: model.label + (model.folder && !model.expanded ? "  " + model.count : "")
            wrapMode: Text.Wrap     // a name is never cut short: it wraps
            font.family: model.folder ? Theme.fontUi : Theme.fontMono
            font.pixelSize: Theme.fontSm
            font.weight: model.picked ? Font.DemiBold : Font.Normal
            color: Theme.textPrimary
        }
    }
}
