import QtQuick 2.15

DefaultFieldForm {
    field.onEditingFinished: if (panel) panel.defaultEdited(key, field.text)
}
