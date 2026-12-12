import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0

MenuItem {
    id: item
    property string iconName: ""
    property string shortcut: ""

    implicitHeight: visible ? Math.max(30, Theme.px(30)) : 0
    contentItem: RowLayout {
        spacing: Theme.s2
        Icon { name: item.iconName; size: 13; visible: item.iconName !== ""; color: Theme.textMuted }
        Text {
            text: item.text
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontSm
            color: item.enabled ? Theme.textPrimary : Theme.textMuted
            Layout.fillWidth: true
        }
        Text {
            visible: item.shortcut !== ""
            text: item.shortcut
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontXs
            color: Theme.textMuted
        }
    }
    background: Rectangle {
        radius: Theme.radiusSm
        color: item.highlighted ? Theme.select : "transparent"
    }
}
