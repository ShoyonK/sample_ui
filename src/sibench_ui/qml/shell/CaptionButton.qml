import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// Minimise, maximise/restore or close at the right of the title bar, sized and coloured like Windows' own.
AbstractButton {
    id: control
    property string iconName: ""
    property string tip: ""
    property bool closes: false   // the close button turns red on hover, as Windows' does

    readonly property color hoverColor: closes ? "#C42B1C" : Theme.select
    readonly property color pressColor: closes ? "#C9473A" : Theme.borderStrong

    hoverEnabled: true
    focusPolicy: Qt.NoFocus   // the keyboard has Alt+F4 and Win+arrows
    implicitWidth: Math.max(46, Theme.px(46))
    Accessible.role: Accessible.Button
    Accessible.name: tip

    contentItem: Icon {
        name: control.iconName
        size: 10
        color: control.closes && (control.hovered || control.pressed) ? "#FFFFFF" : Theme.textPrimary
    }
    background: Rectangle {
        color: control.pressed ? control.pressColor : control.hovered ? control.hoverColor : "transparent"
    }

    ToolTip.visible: hovered && tip !== ""
    ToolTip.text: tip
    ToolTip.delay: 700
}
