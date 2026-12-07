pragma Singleton
import QtQuick 2.15

// The overlay of the window the user is working in, so dialogs open there and not behind a pop-out.
// OverlayTracker keeps it up to date, one per window.
QtObject {
    property Item current: null
    property Item home: null    // the main window's overlay: where dialogs go when a pop-out closes
    property int modalsOpen: 0  // modal dialogs open now (ModalDialog): the app's shortcuts wait while any is
    // A pop-out closed (active or not): a dialog still open on its overlay moves to the window in use
    signal overlayClosed(Item overlay)
}
