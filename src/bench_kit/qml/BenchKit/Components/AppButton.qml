import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0

// variants: run (starts something that keeps going), primary (one main action per card), danger (delete, remove,
// stop), secondary (default), ghost (minor helpers). The rule, with examples, is in docs/EXTENDING.md.
Button {
    id: control
    property string variant: "secondary"
    property string iconName: ""
    property bool small: false
    property bool busy: false
    property string tip: ""
    // only the icon, where there's no room for the words: they stay the accessible name, and the tooltip when
    // there's no other tip
    property bool iconOnly: false

    readonly property color fg: variant === "primary" ? Theme.accentText
                              : variant === "run" ? Theme.runText
                              : variant === "danger" ? Theme.dangerFg : Theme.textPrimary

    hoverEnabled: true
    clip: true
    implicitHeight: small ? Math.max(24, Theme.px(24)) : Math.max(28, Theme.px(28))
    leftPadding: small ? 8 : 10
    rightPadding: small ? 8 : 10
    topPadding: 0
    bottomPadding: 0
    font.family: Theme.fontUi
    font.pixelSize: small ? Theme.fontXs : Theme.fontSm
    font.weight: Font.DemiBold
    opacity: enabled ? 1 : 0.45
    focusPolicy: Qt.StrongFocus
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.description: tip
    ToolTip.visible: hovered && ToolTip.text !== ""
    ToolTip.text: tip !== "" ? tip : iconOnly ? text : ""
    ToolTip.delay: 500

    contentItem: RowLayout {
        spacing: 6
        Icon {
            id: icon
            visible: control.iconName !== "" || control.busy
            name: control.busy ? "sync" : control.iconName
            size: control.small ? 11 : 13
            color: control.fg
            Layout.alignment: Qt.AlignVCenter
        }
        Text {
            visible: !control.iconOnly
            text: control.text
            font: control.font
            color: control.fg
            elide: Text.ElideRight
            // beside its icon (a wide button would otherwise centre the text away from it); centred without one
            horizontalAlignment: icon.visible ? Text.AlignLeft : Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignVCenter
        }
    }

    background: Rectangle {
        radius: Theme.radiusSm
        color: control.variant === "primary" ? (control.hovered ? Theme.accentHover : Theme.accent)
             : control.variant === "run" ? (control.hovered ? Theme.runBgHover : Theme.runBg)
             : control.variant === "ghost" ? (control.hovered ? Theme.select : "transparent")
             : (control.hovered ? Theme.surface2 : Theme.surface)
        border.width: control.variant === "ghost" ? 0 : 1
        border.color: control.variant === "primary" ? Theme.accent
                    : control.variant === "run" ? Theme.runBg
                    : control.variant === "danger" ? Theme.dangerBg : Theme.borderStrong
    }

    FocusRing { }
}
