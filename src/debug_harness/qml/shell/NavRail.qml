import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// One button per page; the current one is lit.
Rectangle {
    id: rail
    implicitWidth: Math.max(76, Theme.px(76))
    color: Theme.surface

    Rectangle {
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.right: parent.right
        width: 1
        color: Theme.border
    }

    ColumnLayout {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.topMargin: Theme.s3
        anchors.rightMargin: 1
        spacing: Theme.s1

        Repeater {
            model: app.pages
            delegate: AbstractButton {
                id: navButton
                objectName: "nav_" + modelData.key
                readonly property bool current: app.page === modelData.key
                Layout.fillWidth: true
                Layout.leftMargin: Theme.s2
                Layout.rightMargin: Theme.s2
                implicitHeight: Math.max(56, Theme.px(56))
                hoverEnabled: true
                Accessible.name: modelData.label
                onClicked: app.navigate(modelData.key)

                background: Rectangle {
                    radius: Theme.radius
                    color: navButton.current ? Theme.select : navButton.hovered ? Theme.surface2 : "transparent"
                    border.width: navButton.visualFocus ? 2 : 0
                    border.color: Theme.focusRing
                }
                contentItem: Column {
                    spacing: 4
                    Item {
                        width: parent.width
                        height: Theme.px(18)
                        Icon {
                            anchors.horizontalCenter: parent.horizontalCenter
                            name: modelData.icon
                            size: 18
                            color: navButton.current ? Theme.textPrimary : Theme.textMuted
                        }
                    }
                    Text {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        text: modelData.label
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontXs
                        font.weight: navButton.current ? Font.DemiBold : Font.Normal
                        color: navButton.current ? Theme.textPrimary : Theme.textMuted
                    }
                }
            }
        }
    }
}
