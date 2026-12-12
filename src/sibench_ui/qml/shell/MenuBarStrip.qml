import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import QtQuick.Window 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

MenuBarStripForm {
    id: bar
    readonly property var appState: app.state

    function toggle(menu, button) {
        if (menu.opened) {
            menu.close()
            return
        }
        menu.popup(button, 0, button.height + 2)
    }

    // popup(button, ...) makes the button the menu's parent, and CloseOnPressOutsideParent leaves a press on it
    // alone: otherwise the press closed the menu and the click opened it again
    readonly property int menuClosePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent

    fileButton.onClicked: toggle(fileMenu, fileButton)
    viewButton.onClicked: toggle(viewMenu, viewButton)
    windowButton.onClicked: toggle(windowMenu, windowButton)

    // ---- title bar: the main window is frameless, so this strip moves, maximises and closes it ----
    readonly property var hostWindow: Window.window
    readonly property bool maximized: hostWindow !== null && hostWindow.visibility === Window.Maximized

    function toggleMaximized() {
        if (maximized)
            hostWindow.showNormal()
        else
            hostWindow.showMaximized()
    }

    titleText.text: hostWindow ? hostWindow.title : ""
    minimizeButton.onClicked: hostWindow.showMinimized()
    maximizeButton.iconName: maximized ? "chromeRestore" : "chromeMaximize"
    maximizeButton.tip: maximized ? "Restore" : "Maximise"
    maximizeButton.onClicked: toggleMaximized()
    closeButton.onClicked: hostWindow.close()

    MouseArea {
        id: drag
        parent: bar.dragArea
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton
        property point pressedAt

        onPressed: pressedAt = Qt.point(mouse.x, mouse.y)
        onDoubleClicked: bar.toggleMaximized()
        // Windows moves the window once the press turns into a drag (so a double-click still reaches us)
        onPositionChanged: {
            if (!pressed || Math.abs(mouse.x - pressedAt.x) + Math.abs(mouse.y - pressedAt.y) < Qt.styleHints.startDragDistance)
                return
            const win = bar.hostWindow
            if (bar.maximized) {
                // like a native title bar: restore, keeping the cursor at the same place along the window
                const inWindow = drag.mapToItem(null, mouse.x, mouse.y)
                const along = inWindow.x / Math.max(1, win.width)
                const cursor = drag.mapToGlobal(mouse.x, mouse.y)
                win.showNormal()
                win.x = Math.round(cursor.x - along * win.width)
                win.y = Math.round(cursor.y - inWindow.y)
            }
            win.startSystemMove()
        }
    }

    AppMenu {
        id: fileMenu
        objectName: "fileMenu"
        closePolicy: bar.menuClosePolicy

        AppMenuItem {
            objectName: "fileMenuSaveSession"
            text: "Save Session…"
            iconName: "save"
            shortcut: "Ctrl+S"
            onTriggered: app.sessions.saveSession()
        }
        AppMenuItem {
            objectName: "fileMenuLoadSession"
            text: "Load Session…"
            iconName: "download"
            onTriggered: app.sessions.openBrowser()
        }
        MenuSeparator {
            padding: 0
            topPadding: 4
            bottomPadding: 4
            contentItem: Rectangle { implicitWidth: 200; implicitHeight: 1; color: Theme.border }
        }
        AppMenuItem {
            objectName: "fileMenuExportSettings"
            text: "Export Settings…"
            iconName: "upload"
            onTriggered: app.settings.exportSettings()
        }
        AppMenuItem {
            objectName: "fileMenuImportSettings"
            text: "Import Settings…"
            iconName: "download"
            onTriggered: app.settings.importSettings()
        }
        MenuSeparator {
            padding: 0
            topPadding: 4
            bottomPadding: 4
            contentItem: Rectangle { implicitWidth: 200; implicitHeight: 1; color: Theme.border }
        }
        AppMenuItem {
            objectName: "fileMenuQuit"
            text: "Quit"
            shortcut: "Ctrl+Q"
            onTriggered: Qt.quit()
        }
    }

    AppMenu {
        id: viewMenu
        objectName: "viewMenu"
        closePolicy: bar.menuClosePolicy

        // Live percentage readout + zoom actions (Ctrl+scroll and Ctrl+=/−/0 step the same scale)
        MenuItem {
            objectName: "viewMenuZoomHeader"
            enabled: false
            implicitHeight: Math.max(26, Theme.px(26))
            contentItem: RowLayout {
                spacing: Theme.s2
                Icon { name: "textSize"; size: 12; color: Theme.textMuted }
                Text {
                    text: "Zoom"
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fontXs
                    font.weight: Font.DemiBold
                    color: Theme.textMuted
                    Layout.fillWidth: true
                }
                Text {
                    objectName: "viewMenuZoomPercent"
                    text: bar.appState.zoomText
                    font.family: Theme.fontMono
                    font.pixelSize: Theme.fontXs
                    font.weight: Font.DemiBold
                    color: Theme.textPrimary
                }
            }
            background: Item {}
        }
        AppMenuItem {
            objectName: "viewMenuZoomIn"
            text: "Zoom In"
            iconName: "add"
            shortcut: "Ctrl+="
            enabled: bar.appState.canZoomIn
            onTriggered: bar.appState.zoomIn()
        }
        AppMenuItem {
            objectName: "viewMenuZoomOut"
            text: "Zoom Out"
            shortcut: "Ctrl+-"
            enabled: bar.appState.canZoomOut
            onTriggered: bar.appState.zoomOut()
        }
        AppMenuItem {
            objectName: "viewMenuZoomReset"
            text: "Reset Zoom (100%)"
            shortcut: "Ctrl+0"
            enabled: bar.appState.zoomText !== "100%"
            onTriggered: bar.appState.resetZoom()
        }
        MenuSeparator {
            padding: 0
            topPadding: 4
            bottomPadding: 4
            contentItem: Rectangle { implicitWidth: 200; implicitHeight: 1; color: Theme.border }
        }
        AppMenuItem {
            objectName: "viewMenuDarkMode"
            text: bar.appState.darkMode ? "Light Mode" : "Dark Mode"
            iconName: bar.appState.darkMode ? "sun" : "moon"
            onTriggered: bar.appState.toggleDarkMode()
        }
        AppMenuItem {
            objectName: "viewMenuToggleDock"
            text: app.dock.collapsed ? "Show Bottom Panels" : "Hide Bottom Panels"
            shortcut: "Ctrl+J"
            onTriggered: app.dock.toggle()
        }
        AppMenuItem {
            objectName: "viewMenuPalette"
            text: "Command Palette…"
            iconName: "search"
            shortcut: "Ctrl+K"
            onTriggered: app.palette.open()
        }
    }

    AppMenu {
        id: windowMenu
        objectName: "windowMenu"
        closePolicy: bar.menuClosePolicy

        AppMenuItem {
            objectName: "windowMenuPopOutLog"
            text: app.log.poppedOut ? "Dock Log Window" : "Pop Out Log Window"
            iconName: "export"
            onTriggered: app.log.setPoppedOut(!app.log.poppedOut)
        }
        AppMenuItem {
            objectName: "windowMenuCloseAll"
            text: "Dock All Pop-out Windows"
            // the popped-out log too: it's a pop-out window like the others
            enabled: app.windows.openKeys.length > 0 || app.log.poppedOut
            onTriggered: {
                app.windows.closeAll()
                app.log.setPoppedOut(false)
            }
        }
    }
}
