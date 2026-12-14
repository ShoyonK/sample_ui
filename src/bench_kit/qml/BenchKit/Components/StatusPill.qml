import QtQuick 2.15
import BenchKit.Theme 1.0

// levels: ok, danger, warn, busy, info
Rectangle {
    id: root
    property string text: ""
    property string level: "ok"
    property bool compact: false
    property bool dropDown: false      // a chevron after the text: pressing the pill opens something (StatusPillButton)
    property bool highlighted: false   // hovered or pressed, when it's a button

    implicitWidth: row.implicitWidth + 20
    implicitHeight: compact ? Math.max(22, Theme.px(22)) : Math.max(26, Theme.px(26))
    radius: height / 2
    color: highlighted ? Theme.surface2 : "transparent"
    border.color: Theme.border

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 6
        Rectangle {
            width: 7; height: 7; radius: 4
            anchors.verticalCenter: parent.verticalCenter
            // info, and busy (which also pulses), in the info hue; anything unknown as a warning
            color: Theme.toneFg(({ ok: "ok", danger: "danger", info: "info", busy: "info" })[root.level] || "warn")
            SequentialAnimation on opacity {
                running: root.level === "busy"
                loops: Animation.Infinite
                alwaysRunToEnd: true
                NumberAnimation { to: 0.25; duration: 500 }
                NumberAnimation { to: 1; duration: 500 }
            }
        }
        Text {
            text: root.text
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontSm
            font.weight: Font.DemiBold
            color: Theme.textPrimary
            anchors.verticalCenter: parent.verticalCenter
        }
        Icon {
            visible: root.dropDown
            name: "chevronDown"
            size: 10
            color: Theme.textMuted
            anchors.verticalCenter: parent.verticalCenter
        }
    }
}
