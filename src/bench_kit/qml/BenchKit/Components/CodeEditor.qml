import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0

// A monospace code editor with line numbers (tracebacks name lines). `code` is the ViewModel's text;
// typing emits edited(text), and only typing: setting `code` doesn't, even where the document changes it (it keeps
// "\n" line endings). Tab inserts four spaces unless read-only; Ctrl+Enter emits runRequested().
// documentReady(doc) hands the QQuickTextDocument to whoever attaches syntax highlighting.
// errorLines / warningLines (1-based) mark those line numbers; goToLine(n) puts the cursor at a line's start.
Rectangle {
    id: root
    property string code: ""
    property string placeholder: ""
    property string shortcutHint: ""   // e.g. "to run": shows [Ctrl] [Enter] to run in the corner
    property string accessibleName: "Code"   // what a screen reader calls it: "Function code", "Test instance XML"
    property bool readOnly: false
    property var errorLines: []
    property var warningLines: []
    property bool _syncing: false     // `code` is being copied in: not an edit

    property alias editor: area
    signal edited(string text)
    signal runRequested()
    signal documentReady(var doc)

    function goToLine(line) {
        var lines = area.text.split("\n")
        var position = 0
        for (var i = 0; i < Math.min(line - 1, lines.length - 1); ++i)
            position += lines[i].length + 1
        area.forceActiveFocus()
        area.cursorPosition = position
        flick.follow(area.cursorRectangle)   // even when the cursor was already there
    }

    function _sync() {
        if (area.text === code)
            return
        _syncing = true
        area.text = code
        _syncing = false
    }

    radius: Theme.radius
    color: Theme.surface
    border.color: area.activeFocus ? Theme.textPrimary : Theme.borderStrong
    clip: true

    onCodeChanged: _sync()
    Component.onCompleted: {
        _sync()
        documentReady(area.textDocument)
    }

    Flickable {
        id: flick
        anchors.fill: parent
        anchors.margins: 1
        clip: true
        contentWidth: Math.max(width, gutter.width + area.implicitWidth)
        contentHeight: Math.max(height, area.implicitHeight)
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: AppScrollBar {}
        ScrollBar.horizontal: AppScrollBar {}

        function follow(r) {
            if (r.y < contentY) contentY = r.y
            else if (r.y + r.height > contentY + height) contentY = r.y + r.height - height
            var x = r.x + gutter.width
            if (x < contentX + gutter.width) contentX = Math.max(0, x - gutter.width - 20)
            else if (x > contentX + width - 20) contentX = x - width + 20
        }

        Rectangle {
            id: gutter
            width: Math.max(36, digits.implicitWidth + 18)
            height: flick.contentHeight
            color: Theme.surface2
            Column {
                y: area.topPadding
                width: parent.width
                Repeater {
                    model: Math.max(1, area.lineCount)
                    Rectangle {
                        id: number
                        readonly property bool error: root.errorLines.indexOf(index + 1) >= 0
                        readonly property bool warning: !error && root.warningLines.indexOf(index + 1) >= 0
                        objectName: "codeEditorLine_" + (index + 1)
                        width: gutter.width
                        height: area.lineCount > 0 ? area.contentHeight / area.lineCount : 16
                        color: error ? Theme.dangerBg : warning ? Theme.warnBg : "transparent"
                        Rectangle {   // a bar at the edge: the mark doesn't rely on colour alone
                            visible: number.error || number.warning
                            width: 3
                            height: parent.height
                            color: number.error ? Theme.dangerFg : Theme.warnFg
                        }
                        Text {
                            width: parent.width - 8
                            height: parent.height
                            horizontalAlignment: Text.AlignRight
                            verticalAlignment: Text.AlignVCenter
                            text: index + 1
                            font.family: Theme.fontMono
                            font.pixelSize: Theme.fontXs
                            font.weight: number.error || number.warning ? Font.DemiBold : Font.Normal
                            color: number.error ? Theme.dangerFg : number.warning ? Theme.warnFg : Theme.textMuted
                        }
                    }
                }
            }
            Text { id: digits; visible: false; text: area.lineCount; font.family: Theme.fontMono; font.pixelSize: Theme.fontXs }
        }

        TextArea {
            id: area
            objectName: "codeEditorArea"
            x: gutter.width
            width: Math.max(flick.width - gutter.width, implicitWidth)
            height: Math.max(flick.height, implicitHeight)
            padding: 10
            wrapMode: TextEdit.NoWrap
            selectByMouse: true
            persistentSelection: true
            textFormat: TextEdit.PlainText
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontMd
            color: Theme.textPrimary
            selectionColor: Theme.infoFg
            selectedTextColor: Theme.selectedText
            placeholderText: root.placeholder
            placeholderTextColor: Theme.textMuted
            background: null
            Accessible.name: root.accessibleName
            readOnly: root.readOnly
            onTextChanged: if (!root._syncing && text !== root.code) root.edited(text)
            onCursorRectangleChanged: flick.follow(cursorRectangle)
            Keys.onPressed: function(event) {
                if (event.key === Qt.Key_Tab && !root.readOnly) {
                    area.remove(area.selectionStart, area.selectionEnd)
                    area.insert(area.cursorPosition, "    ")
                    event.accepted = true
                } else if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                           && (event.modifiers & Qt.ControlModifier)) {
                    root.runRequested()
                    event.accepted = true
                }
            }
        }
    }

    // A quiet reminder of the shortcut, clearer while typing in the editor
    Rectangle {
        objectName: "codeEditorShortcutHint"
        visible: root.shortcutHint !== ""
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: Theme.s4
        anchors.bottomMargin: Theme.s3
        width: hintRow.implicitWidth + 12
        height: hintRow.implicitHeight + 8
        radius: Theme.radiusSm
        color: Theme.surface
        opacity: area.activeFocus ? 0.95 : 0.5
        Behavior on opacity { NumberAnimation { duration: 150 } }
        Row {
            id: hintRow
            anchors.centerIn: parent
            spacing: Theme.s1
            Repeater {
                model: ["Ctrl", "Enter"]
                delegate: Rectangle {
                    width: keyLabel.implicitWidth + 10
                    height: keyLabel.implicitHeight + 4
                    radius: 3
                    color: Theme.surface2
                    border.color: Theme.borderStrong
                    Text {
                        id: keyLabel
                        anchors.centerIn: parent
                        text: modelData
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontXs
                        color: Theme.textMuted
                    }
                }
            }
            Text {
                text: root.shortcutHint
                anchors.verticalCenter: parent.verticalCenter
                font.family: Theme.fontUi
                font.pixelSize: Theme.fontXs
                color: Theme.textMuted
            }
        }
    }
}
