import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0

TextField {
    id: control
    property bool mono: false
    property string leadingIcon: ""
    property bool selectOnFocus: false  // numeric settings: click in and type to replace
    property bool invalid: false        // red border (e.g. req 32 input validation)

    // For a field showing a value that keeps changing (a poll, a live reading): bind `value` instead of `text`.
    // It shows each new value until the user types, then leaves their text alone until takeValue() (to show the
    // current value again) or `edited = false` (the next new value shows).
    property string value: ""
    property bool edited: false
    function takeValue() {
        edited = false
        text = value
    }
    onValueChanged: if (!edited) text = value
    onTextEdited: edited = true
    Component.onCompleted: if (value !== "" && !edited) text = value   // fields binding `text` keep theirs

    onActiveFocusChanged: if (activeFocus && selectOnFocus) selectAll()

    implicitHeight: Math.max(28, Theme.px(28))
    leftPadding: leadingIcon !== "" ? 9 + Theme.px(13) + 6 : 9
    rightPadding: 9
    topPadding: 0
    bottomPadding: 0
    verticalAlignment: TextInput.AlignVCenter
    font.family: mono ? Theme.fontMono : Theme.fontUi
    font.pixelSize: mono ? Theme.fontMd : Theme.fontSm
    color: Theme.textPrimary
    placeholderTextColor: Theme.textMuted
    selectionColor: Theme.infoFg
    selectedTextColor: Theme.selectedText
    selectByMouse: true

    Accessible.name: placeholderText
    background: Rectangle {
        radius: Theme.radiusSm
        color: control.enabled ? Theme.surface : Theme.surface2
        border.width: 1
        border.color: control.invalid ? Theme.dangerFg : control.activeFocus ? Theme.textPrimary : Theme.borderStrong
        Icon {
            visible: control.leadingIcon !== ""
            name: control.leadingIcon
            size: 13
            anchors.left: parent.left
            anchors.leftMargin: 9
            anchors.verticalCenter: parent.verticalCenter
        }
    }
}
