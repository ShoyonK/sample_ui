import QtQuick 2.15
import QtQuick.Controls 2.15
import "../theme"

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
        color: Theme.textPrimary
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    indicator: Icon {
        x: control.width - width - 8
        y: (control.height - height) / 2
        name: "chevronDown"
        size: 10
    }
    background: Rectangle {
        radius: Theme.radiusSm
        color: Theme.surface
        border.color: Theme.borderStrong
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
