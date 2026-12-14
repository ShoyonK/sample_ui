import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Components 1.0
import "../dialogs"

// Shows whatever InteractionService requests are pending, plus the disconnect dialog. (The connect drop-down hangs
// from the top bar's status pill, TopBar.qml.)
Item {
    OverlayTracker { isHome: true }
    ConfirmDialog { }
    AlertDialog { }
    PromptDialog { }
    ActionViewDialog { }
    ActionEditDialog { }
    FormulaDialog { }
    CodeDialog { }
    ReadProgressDialog { vm: app.readAll; name: "readAll" }
    CommandPalette { }
    SessionBrowserDialog { }
    DumpPickerDialog { }
    ReadProgressDialog { vm: app.dumpProgress; name: "dumpProgress" }
    WifiResultDialog { }
    DisconnectDialog { }
    // In a popup of its own, above the dialogs: as a plain item it was drawn under every popup, so a toast about
    // a dialog (an invalid value in Edit action) showed dimmed behind that dialog's backdrop. Never modal, so it
    // only takes clicks on the toasts themselves.
    Popup {
        objectName: "toastLayer"
        visible: true
        modal: false
        dim: false
        focus: false
        closePolicy: Popup.NoAutoClose
        z: 1000
        padding: 0
        background: null
        width: stack.width
        height: stack.implicitHeight
        x: parent ? parent.width - width - 20 : 0
        y: parent ? parent.height - height - 40 : 0
        contentItem: ToastStack { id: stack }
    }
}
