import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import SequenceEditor 1.0

Card {
    id: root
    width: 420
    height: 360
    title: "Validation"
    subtitle: "live"

    property var validation: DesignData.validation
    // As a popup the list is as tall as its messages, up to this, then scrolls
    property real maxListHeight: 400

    Flickable {
        id: valFlick
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 40
        Layout.preferredHeight: Math.min(valCol.implicitHeight, root.maxListHeight)
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        contentWidth: width
        contentHeight: valCol.implicitHeight

        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        Column {
            id: valCol
            width: valFlick.width - 10

            Repeater {
                model: root.validation
                Item {
                    id: msg
                    width: valCol.width
                    implicitHeight: msgText.implicitHeight + 14

                    property color tone: modelData.level === "error" ? Theme.errText
                                       : modelData.level === "warn" ? Theme.warnText
                                       : modelData.level === "ok" ? Theme.okText
                                       : Theme.textMuted

                    Rectangle { width: parent.width; height: 1; color: Theme.divider }

                    Text {
                        x: 0
                        y: 7
                        width: Math.round(16 * Theme.fontScale)
                        text: modelData.level === "error" ? "✕"
                            : modelData.level === "warn" ? "⚠"
                            : modelData.level === "ok" ? "✓" : "ⓘ"
                        font.pixelSize: Theme.fontBody
                        color: msg.tone
                    }
                    Text {
                        id: msgText
                        x: Math.round(22 * Theme.fontScale)
                        y: 7
                        width: parent.width - Math.round(22 * Theme.fontScale)
                        text: modelData.text
                        wrapMode: Text.WordWrap
                        font.pixelSize: Theme.fontBody
                        color: msg.tone
                    }
                }
            }
        }
    }
}
