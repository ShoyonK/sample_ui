import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// Header + rows for register fields. Column widths live here so header and rows always agree.
Item {
    id: table
    clip: true
    property alias model: list.model
    property bool showCalculated: false
    property bool canWrite: true   // the register can be written now (connected, writes allowed)
    property string widestValue: ""
    signal valueEdited(int row, string text)
    signal noteEdited(string fullName, string text)
    signal watchClicked(int row)
    signal loggerClicked(int row)
    signal formulaClicked(int row)

    // Measure the longest formatted field value so binary fields expand instead of eliding with "…".
    TextMetrics {
        id: valueMetrics
        font.family: Theme.fontMono
        font.pixelSize: Theme.fontSm
        text: table.widestValue
    }

    readonly property var columns: ({
        bits: 50, name: 150, access: 104,
        value: Math.max(96, Theme.px(96), Math.ceil(valueMetrics.advanceWidth) + 24),
        enumName: 110, calc: showCalculated ? 120 : 0, actions: 92, notes: 210
    })
    readonly property real fixedWidth: 24 + columns.bits + columns.name + columns.access + columns.value
                                       + columns.enumName + columns.calc + columns.actions + columns.notes
    // Description takes what's left, down to 160; narrower than that, the table scrolls sideways instead of
    // cutting off the actions and notes.
    readonly property real rowWidth: Math.max(width, fixedWidth + 160)
    readonly property real descWidth: rowWidth - fixedWidth

    Row {
        id: header
        x: 12 - list.contentX
        height: 30
        Repeater {
            model: [
                { label: "Bits", w: table.columns.bits }, { label: "Name", w: table.columns.name },
                { label: "Access", w: table.columns.access }, { label: "Value", w: table.columns.value },
                { label: "Enum", w: table.columns.enumName }, { label: "Calculated", w: table.columns.calc },
                { label: "Description", w: table.descWidth }, { label: "", w: table.columns.actions },
                { label: "Notes", w: table.columns.notes }
            ]
            delegate: Text {
                width: modelData.w
                height: header.height
                visible: modelData.w > 0
                text: modelData.label
                verticalAlignment: Text.AlignVCenter
                font.family: Theme.fontUi
                font.pixelSize: Theme.fontXs
                font.weight: Font.DemiBold
                color: Theme.textMuted
                elide: Text.ElideRight
            }
        }
    }

    Rectangle {
        anchors.top: header.bottom
        width: parent.width
        height: 1
        color: Theme.border
    }

    ListView {
        id: list
        anchors.top: header.bottom
        anchors.topMargin: 1
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        contentWidth: table.rowWidth
        flickableDirection: Flickable.AutoFlickIfNeeded
        ScrollBar.vertical: AppScrollBar {}
        ScrollBar.horizontal: AppScrollBar {}
        delegate: FieldRow {
            width: table.rowWidth
            columns: table.columns
            descWidth: table.descWidth
            canWrite: table.canWrite
            onValueEdited: table.valueEdited(index, text)
            onNoteEdited: table.noteEdited(fullName, text)
            onWatchClicked: table.watchClicked(index)
            onLoggerClicked: table.loggerClicked(index)
            onFormulaClicked: table.formulaClicked(index)
        }
    }
}
