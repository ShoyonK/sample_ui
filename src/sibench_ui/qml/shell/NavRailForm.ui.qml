import QtQuick 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

Rectangle {
    id: root
    implicitWidth: Math.max(68, Theme.px(76))
    clip: true
    color: Theme.surface

    property alias pagesRepeater: pagesRepeater
    property alias settingsButton: settingsButton

    Flickable {
        anchors.top: parent.top
        anchors.bottom: settingsButton.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.topMargin: Theme.s2
        anchors.bottomMargin: Theme.s1
        clip: true
        contentHeight: navColumn.implicitHeight
        boundsBehavior: Flickable.StopAtBounds

        Column {
            id: navColumn
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 2

            Repeater {
                id: pagesRepeater
                model: ["registers", "watch", "actions", "sequences"]
                delegate: NavButton {
                    pageKey: modelData
                }
            }
        }
    }

    NavButton {
        id: settingsButton
        objectName: "nav_settings"
        pageKey: "settings"
        iconName: "settings"
        label: "Settings"
        anchors.bottom: parent.bottom
        anchors.bottomMargin: Theme.s2
        anchors.horizontalCenter: parent.horizontalCenter
    }

    Rectangle {
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: 1
        color: Theme.border
    }
}
