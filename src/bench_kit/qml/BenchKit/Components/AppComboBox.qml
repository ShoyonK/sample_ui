import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0

ComboBox {
    id: control
    implicitHeight: Math.max(24, Theme.px(24))
    font.family: Theme.fontUi
    font.pixelSize: Theme.fontXs
    property string accessibleName: ""   // the label shown beside it; screen readers read the value separately
    Accessible.name: accessibleName

    contentItem: Text {
        leftPadding: Theme.s2
        rightPadding: Theme.s6
        text: control.displayText
        font: control.font
        color: control.enabled ? Theme.textPrimary : Theme.textMuted
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    indicator: Icon {
        x: control.width - width - 8
        y: (control.height - height) / 2
        name: "chevronDown"
        size: 10
        opacity: control.enabled ? 1 : 0.4
    }
    // disabled looks it (as AppTextField); keyboard focus shows as AppTextField's does
    background: Rectangle {
        radius: Theme.radiusSm
        color: control.enabled ? Theme.surface : Theme.surface2
        border.color: control.visualFocus ? Theme.textPrimary : Theme.borderStrong
    }
    popup.background: Rectangle {
        radius: Theme.radiusSm
        color: Theme.surface
        border.color: Theme.border
    }
    delegate: ItemDelegate {
        width: control.width
        height: Math.max(26, Theme.px(26))
        contentItem: Text {
            text: modelData
            font: control.font
            color: Theme.textPrimary
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle { color: highlighted ? Theme.select : Theme.surface }
        highlighted: control.highlightedIndex === index
    }
}
