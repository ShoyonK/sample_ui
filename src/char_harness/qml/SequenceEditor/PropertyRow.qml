import QtQuick 2.15

PropertyRowForm {
    field.onEditingFinished: {
        if (!panel) return
        if (mixed && field.text === "") return     // left a mixed value alone
        panel.editProperty(name, field.text)
    }
    resetArea.onClicked: if (panel) panel.resetProperty(name)
    // show long values from the start, not scrolled to the end
    Component.onCompleted: field.cursorPosition = 0
}
