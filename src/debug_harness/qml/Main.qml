import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import QtQuick.Window 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0
import "shell"
import "pages/setup"
import "pages/tests"
import "pages/sequences"
import "pages/diagnostics"
import "pages/settings"

ApplicationWindow {
    id: window
    objectName: "mainWindow"
    width: 1440
    height: 900
    minimumWidth: 1100
    minimumHeight: 680
    visible: true
    title: "Debug Harness"
    color: Theme.canvas
    font.family: Theme.fontUi
    font.pixelSize: Theme.fontMd

    Binding {
        target: Theme
        property: "dark"
        value: app.darkMode
    }
    Binding {
        target: Theme
        property: "fontScale"
        value: app.fontScale
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        TopBar {
            Layout.fillWidth: true
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            NavRail {
                Layout.fillHeight: true
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 0

                StackLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    currentIndex: ["setup", "tests", "sequences", "diagnostics", "settings"].indexOf(app.page)

                    SetupPage { }
                    TestsPage { }
                    SequencesPage { }
                    DiagnosticsPage { }
                    SettingsPage { }
                }
                RunBar {
                    Layout.fillWidth: true
                }
                ConsoleDock {
                    Layout.fillWidth: true
                    // a quarter of the window at most: at 150 % in a small window the pages need the room
                    Layout.preferredHeight: Math.min(Math.max(150, Theme.px(170)), window.height * 0.25)
                }
            }
        }
        StatusBar {
            Layout.fillWidth: true
        }
    }

    ProfileDialog { }
    ConfirmDialog { }
    StartupDialog { }
    PlanDialog { }

    // H-RUN-13: with a session open the window asks first, and closes once the session is closed
    // Closing, it takes the Sequences XML's own window with it: left open, that window kept the app running
    onClosing: function(close) {
        close.accepted = app.requestQuit()
        if (close.accepted)
            app.sequences.dockXml()
    }
    Connections {
        target: app
        function onQuitReady() { window.close() }
    }

    Shortcut {
        sequences: ["Ctrl+=", "Ctrl++"]
        onActivated: app.zoomIn()
    }
    Shortcut {
        sequence: "Ctrl+-"
        onActivated: app.zoomOut()
    }
    Shortcut {
        sequence: "Ctrl+0"
        onActivated: app.resetZoom()
    }
    Shortcut {
        sequence: "Ctrl+Q"
        onActivated: window.close()     // through onClosing: never past an open session
    }
}
