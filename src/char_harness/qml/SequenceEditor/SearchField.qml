import QtQuick 2.15
import BenchKit.Components 1.0
import QtQuick.Controls 2.15

// Text field that clears itself on Esc. Used by the coverage search.
AppTextField {
    Keys.onEscapePressed: function(event) {
        if (text !== "") {
            text = ""
            event.accepted = true
        } else {
            event.accepted = false
        }
    }
}
