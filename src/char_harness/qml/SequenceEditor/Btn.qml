import QtQuick 2.15
import BenchKit.Components 1.0
import SequenceEditor 1.0

// The kit's button (AppButton), with the editor's `primary` and `danger` flags, at the editor's text size. Forms
// expose a Btn by alias and the logic file connects `someButton.onClicked: ...`.
AppButton {
    property bool primary: false
    property bool danger: false
    text: "Button"
    variant: primary ? "primary" : danger ? "danger" : "secondary"
    font.pixelSize: small ? Theme.fontSmall : Theme.fontBody
    implicitHeight: small ? Theme.smallControlHeight : Theme.controlHeight
}
