import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0

// A StatusPill you can press, with a chevron: the status, and the drop-down that acts on it, in one place.
Button {
    id: control
    property string level: "ok"
    property string tip: ""

    hoverEnabled: true
    padding: 0
    focusPolicy: Qt.StrongFocus
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.description: tip
    ToolTip.visible: hovered && tip !== "" && !checked
    ToolTip.text: tip
    ToolTip.delay: 500

    contentItem: Item { }
    background: StatusPill {
        text: control.text
        level: control.level
        dropDown: true
        highlighted: control.hovered || control.down || control.checked
    }

    FocusRing { }
}
