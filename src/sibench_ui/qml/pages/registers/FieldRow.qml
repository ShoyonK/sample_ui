import QtQuick 2.15
import QtQml 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0
import SiBench.Widgets 1.0

Rectangle {
    id: row
    property var columns
    property real descWidth: 200
    property bool editing: false
    property bool canWrite: true
    signal valueEdited(string text)
    signal noteEdited(string fullName, string text)
    signal watchClicked()
    signal loggerClicked()
    signal formulaClicked()

    objectName: "fieldRow_" + model.name

    // Rows are reused in place when another register opens, so an edit in progress belongs to the field it
    // started on: the value editor closes, and a note being typed is saved to its own field.
    readonly property string fieldKey: model.fullName || ""
    onFieldKeyChanged: {
        editing = false
        commitNote()
        noteInput.focus = false
    }
    // A register with another number of fields resets the model: the rows go without fieldKey changing.
    Component.onDestruction: commitNote()
    function commitNote() {
        if (!noteInput.edited)
            return
        var name = noteInput.editingFor, text = noteInput.text
        noteInput.edited = false
        noteEdited(name, text)
    }
    width: ListView.view ? ListView.view.width : 900
    height: Math.max(40, descText.implicitHeight + 16)
    color: hover.hovered ? Theme.surface2 : "transparent"
    HoverHandler { id: hover }

    Row {
        x: 12
        height: parent.height

        Text {
            width: row.columns.bits; height: parent.height
            text: model.bits
            verticalAlignment: Text.AlignVCenter
            font.family: Theme.fontMono; font.pixelSize: Theme.fontSm; color: Theme.textPrimary
        }
        Text {
            width: row.columns.name; height: parent.height
            text: model.name
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
            font.family: Theme.fontMono; font.pixelSize: Theme.fontSm; font.weight: Font.DemiBold; color: Theme.textPrimary
        }
        Item {
            width: row.columns.access; height: parent.height
            Chip { anchors.verticalCenter: parent.verticalCenter; text: model.accessText; tone: SiTheme.accessTone(model.accessKey) }
        }

        // value: double-click to edit when writable, Enter writes (req 5 auto-write)
        Rectangle {
            width: row.columns.value - 8; height: parent.height
            color: model.changed ? SiTheme.changed : "transparent"
            Text {
                visible: !row.editing
                anchors.fill: parent
                anchors.leftMargin: 6
                anchors.rightMargin: 4
                text: model.valueText
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
                font.family: Theme.fontMono; font.pixelSize: Theme.fontSm
                color: model.hasValue ? (model.editable ? Theme.textPrimary : Theme.textMuted) : Theme.borderStrong
            }
            AppTextField {
                id: valueEditor
                objectName: "fieldValueEditor_" + model.name
                visible: row.editing
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width
                mono: true
                onAccepted: { row.editing = false; row.valueEdited(text) }
                onActiveFocusChanged: if (!activeFocus) row.editing = false
                Keys.onEscapePressed: row.editing = false
            }
            TapHandler {
                // a writable field, and a DUT it can be written to now: the editor opened while disconnected too
                enabled: model.editable && row.canWrite && !row.editing
                onDoubleTapped: {
                    valueEditor.text = model.valueText === "—" ? "" : model.valueText
                    row.editing = true
                    valueEditor.forceActiveFocus()
                    valueEditor.selectAll()
                }
            }
            // req 5 tooltips: changed value, or a value not read yet
            ToolTip.visible: valueHover.hovered && (model.changedTip !== "" || !model.hasValue)
            ToolTip.text: model.changedTip !== "" ? model.changedTip : "Value not read yet - may not be accurate"
            HoverHandler { id: valueHover }
        }
        Item { width: 8; height: 1 }

        Text {
            width: row.columns.enumName; height: parent.height
            text: model.enumName || "—"
            verticalAlignment: Text.AlignVCenter
            font.family: Theme.fontMono; font.pixelSize: Theme.fontSm
            color: model.enumName ? Theme.okFg : Theme.borderStrong
        }
        Text {
            visible: row.columns.calc > 0
            width: row.columns.calc; height: parent.height
            text: model.calcText || "—"
            verticalAlignment: Text.AlignVCenter
            font.family: Theme.fontMono; font.pixelSize: Theme.fontSm
            color: model.calcText ? Theme.infoFg : Theme.borderStrong
            HoverHandler { id: calcHover }
            ToolTip.visible: calcHover.hovered && model.calcText !== ""
            ToolTip.text: "Calculated value from formula"
        }
        Text {
            id: descText
            width: row.descWidth; height: parent.height
            text: model.description
            verticalAlignment: Text.AlignVCenter
            wrapMode: Text.WordWrap
            rightPadding: Theme.s2
            font.family: Theme.fontUi; font.pixelSize: Theme.fontMd; color: Theme.textMuted
        }
        Row {
            width: row.columns.actions; height: parent.height
            spacing: 2
            IconButton {
                anchors.verticalCenter: parent.verticalCenter
                objectName: "watchButton_" + model.name
                iconName: "eye"; tip: "Add to watch list"
                onClicked: row.watchClicked()
            }
            IconButton {
                anchors.verticalCenter: parent.verticalCenter
                objectName: "loggerButton_" + model.name
                iconName: "chart"; tip: "Add to data logger"
                onClicked: row.loggerClicked()
            }
            IconButton {
                anchors.verticalCenter: parent.verticalCenter
                objectName: "formulaButton_" + model.name
                iconName: "edit"; tip: model.hasFormula ? "Edit formula" : "Add formula"
                iconColor: model.hasFormula ? Theme.infoFg : Theme.textMuted
                onClicked: row.formulaClicked()
            }
        }

        // notes: always editable, auto-saved (req 10)
        Rectangle {
            width: row.columns.notes; height: parent.height
            color: model.hasNote ? SiTheme.noteBg : "transparent"
            HoverHandler { id: noteHover }
            ToolTip.visible: noteHover.hovered && !noteInput.activeFocus
            ToolTip.text: "Click to edit note"
            ToolTip.delay: 600
            TextInput {
                id: noteInput
                objectName: "noteInput_" + model.name
                anchors.fill: parent
                anchors.leftMargin: Theme.s2
                anchors.rightMargin: Theme.s2
                verticalAlignment: TextInput.AlignVCenter
                property bool edited: false       // typed since the last save: the model doesn't overwrite it
                property string editingFor: ""
                Binding on text { value: model.note || ""; when: !noteInput.edited; restoreMode: Binding.RestoreNone }
                onTextEdited: if (!edited) { edited = true; editingFor = row.fieldKey }
                clip: true
                selectByMouse: true
                font.family: Theme.fontUi; font.pixelSize: Theme.fontMd; color: Theme.textPrimary
                onEditingFinished: row.commitNote()
                Text {
                    visible: !noteInput.text && !noteInput.activeFocus
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Add a note"
                    font: noteInput.font
                    color: Theme.textMuted
                }
            }
        }
    }

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 1
        color: Theme.border
    }
}
