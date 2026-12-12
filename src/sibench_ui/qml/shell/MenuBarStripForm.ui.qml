import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// The window's title bar: the app icon, the File, View and Window menus, the title, and the caption buttons.
// The main window is frameless, so this strip is where it is dragged from.
Rectangle {
    id: root
    implicitHeight: Math.max(32, Theme.px(32))
    color: Theme.surface2

    property alias fileButton: fileButton
    property alias viewButton: viewButton
    property alias windowButton: windowButton
    property alias dragArea: dragArea
    property alias titleText: titleText
    property alias minimizeButton: minimizeButton
    property alias maximizeButton: maximizeButton
    property alias closeButton: closeButton

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 8
        spacing: 2

        Image {
            source: "../assets/sibench.png"
            // the full 256 px image scaled down smoothly, so it stays sharp on high-DPI screens
            fillMode: Image.PreserveAspectFit
            smooth: true
            mipmap: true
            Layout.preferredWidth: Math.max(16, Theme.px(16))
            Layout.preferredHeight: Math.max(16, Theme.px(16))
            Layout.rightMargin: 4
            // centred on the menu text's capitals, which sit about 1 px below the strip's middle
            Layout.topMargin: 2
        }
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

        // empty title-bar space: drag to move, double-click to maximise or restore
        Item {
            id: dragArea
            objectName: "titleBarDragArea"
            Layout.fillWidth: true
            Layout.fillHeight: true

            Text {
                id: titleText
                objectName: "titleBarTitle"
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: 12
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
                font.family: Theme.fontUi
                font.pixelSize: Theme.fontSm
                color: Theme.textMuted
            }
        }

        CaptionButton {
            id: minimizeButton
            objectName: "minimizeButton"
            iconName: "chromeMinimize"
            tip: "Minimise"
            Layout.fillHeight: true
        }
        CaptionButton {
            id: maximizeButton
            objectName: "maximizeButton"
            iconName: "chromeMaximize"
            tip: "Maximise"
            Layout.fillHeight: true
        }
        CaptionButton {
            id: closeButton
            objectName: "closeButton"
            iconName: "chromeClose"
            tip: "Close"
            closes: true
            Layout.fillHeight: true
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
