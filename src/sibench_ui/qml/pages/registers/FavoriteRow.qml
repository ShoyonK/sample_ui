import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

Rectangle {
    id: row
    signal activated()
    signal removeRequested()

    objectName: "favorite_" + model.fullName
    width: ListView.view ? ListView.view.width : 180
    height: Math.max(42, Theme.px(42))
    radius: Theme.radiusSm
    color: hover.hovered ? Theme.surface2 : "transparent"

    HoverHandler { id: hover }
    TapHandler {
        acceptedButtons: Qt.LeftButton
        onTapped: row.activated()
    }
    TapHandler {
        acceptedButtons: Qt.RightButton
        onTapped: menu.popup()
    }
    AppMenu {
        id: menu
        AppMenuItem {
            text: "Remove from favorites"
            onTriggered: row.removeRequested()
        }
    }

    Row {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: Theme.s2
        anchors.rightMargin: Theme.s2
        anchors.verticalCenter: parent.verticalCenter
        spacing: Theme.s2
        Icon {
            id: starIcon
            name: "starFilled"
            size: 13
            color: Theme.warnFg
            anchors.verticalCenter: parent.verticalCenter
        }
        Column {
            width: Math.max(0, parent.width - starIcon.width - parent.spacing)
            Text {
                width: parent.width
                elide: Text.ElideRight
                text: model.fullName
                font.family: Theme.fontMono
                font.pixelSize: Theme.fontSm
                color: Theme.textPrimary
            }
            Text {
                width: parent.width
                elide: Text.ElideRight
                text: model.address
                font.family: Theme.fontMono
                font.pixelSize: Theme.fontXs
                color: Theme.textMuted
            }
        }
    }
}
