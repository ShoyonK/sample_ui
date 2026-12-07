import QtQuick 2.15
import QtQuick.Layouts 1.15
import "../theme"
import "../components"

// Slim window menu bar above the main toolbar (File, View, Window).
Rectangle {
    id: root
    implicitHeight: Math.max(28, Theme.px(28))
    color: Theme.surface2

    property alias fileButton: fileButton
    property alias viewButton: viewButton
    property alias windowButton: windowButton

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 8
        anchors.rightMargin: 8
        spacing: 2

        AppButton {
            id: fileButton
            objectName: "fileMenuButton"
            text: "File"
            variant: "ghost"
            small: true
        }
        AppButton {
            id: viewButton
            objectName: "viewButton"
            text: "View"
            variant: "ghost"
            small: true
        }
        AppButton {
            id: windowButton
            objectName: "windowMenuButton"
            text: "Window"
            variant: "ghost"
            small: true
        }
        Item {
            Layout.fillWidth: true
        }
    }

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 1
        color: Theme.border
    }
}
