import QtQuick 2.15
import QtQml 2.15
import QtQuick.Controls 2.15
import QtQuick.Window 2.15
import BenchKit.Theme 1.0
import "shell"
import BenchKit.Components 1.0

ApplicationWindow {
    id: window
    objectName: "mainWindow"
    width: 1600
    height: 950
    minimumWidth: 1180
    minimumHeight: 700
    visible: true
    title: "SiBench — " + app.state.chipLabel
    // no Windows title bar: the menu strip at the top (MenuBarStrip) is the title bar, with its own buttons
    flags: Qt.Window | Qt.FramelessWindowHint
    color: Theme.canvas
    // Pop-out windows don't keep the app running once the main window is closed.
    onClosing: Qt.quit()
    font.family: Theme.fontUi
    font.pixelSize: Theme.fontMd

    Binding {
        target: Theme
        property: "dark"
        value: app.state.darkMode
    }
    Binding {
        target: Theme
        property: "fontScale"
        value: app.state.fontScale
    }

    AppShell {
        anchors.fill: parent
    }

    DialogHost {
        anchors.fill: parent
    }

    // the frameless window's border and resize handles, above everything so the edges stay grabbable
    WindowResizeFrame {
        anchors.fill: parent
        z: 1000
    }

    LogWindow { }

    // Pages, their parts (watch list, data logger, tools) and graphs opened in their own windows (app.windows).
    Instantiator {
        model: app.windows.model
        delegate: PopoutWindow {
            key: model.key
            kind: model.kind
            arg: model.arg
            heading: model.title
            width: model.width
            height: model.height
        }
    }

    Shortcut {
        sequence: "Ctrl+Q"
        context: Qt.ApplicationShortcut   // from a pop-out window too, not only the main one
        onActivated: Qt.quit()
    }

    // F5 read, Ctrl+R run checked, Ctrl+1..9 pages and the rest: one table in Python, also shown in the palette
    Repeater {
        model: app.palette.shortcuts
        delegate: Item {
            Shortcut {
                sequence: modelData.sequence
                context: Qt.ApplicationShortcut
                // Application-wide shortcuts ignore modal dialogs: Ctrl+R ran the checked actions behind a
                // confirmation, F5 read behind it. They wait until it's answered.
                enabled: ActiveOverlay.modalsOpen === 0
                onActivated: app.palette.trigger(modelData.kind, modelData.key)
            }
        }
    }

    Shortcut {
        sequence: "Ctrl+K"
        context: Qt.ApplicationShortcut
        enabled: ActiveOverlay.modalsOpen === 0
        onActivated: app.palette.open()
    }
}
