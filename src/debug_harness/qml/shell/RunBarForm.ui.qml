import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// What this window started last, above the console on every page: a session opening or closing, a run, and how
// it went, with Cancel while a run goes. Each step's result is in the console below it.
Rectangle {
    id: root
    implicitHeight: row.implicitHeight + 2 * Theme.s2
    color: Theme.surface
    border.color: Theme.border

    property alias titleLabel: titleLabel
    property alias outcomePill: outcomePill
    property alias messageLabel: messageLabel
    property alias copyOutcomeButton: copyOutcomeButton
    property alias abortButton: abortButton

    RowLayout {
        id: row
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.leftMargin: Theme.s4
        anchors.rightMargin: Theme.s4
        spacing: Theme.s3

        Text {
            id: titleLabel
            objectName: "runTitle"
            Layout.fillWidth: true
            Layout.maximumWidth: implicitWidth
            text: "Run of Debug_Sequence"
            wrapMode: Text.Wrap     // it can name an instance: never cut short
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontSm
            font.weight: Font.DemiBold
            color: Theme.textPrimary
        }
        StatusPill {
            id: outcomePill
            objectName: "runOutcome"
            text: "Running"
            level: "busy"
        }
        Text {
            id: messageLabel
            objectName: "runMessage"
            Layout.fillWidth: true
            text: "Step 2 of 3: T.GpPmonTest.01.LPW.0001.0000.0000.0000 · 1 of 3 done"
            // two lines at most, so a long reason doesn't push the page up: the instance it names comes first and
            // fits in them; the rest is in the tip, and Copy has all of it
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontSm
            color: Theme.textMuted
            ToolTip.visible: messageHover.hovered && truncated
            ToolTip.text: text
            ToolTip.delay: 400
            HoverHandler {
                id: messageHover
            }
        }
        IconButton {
            id: copyOutcomeButton
            objectName: "copyOutcomeButton"
            iconName: "copy"
            tip: "Copy the error"
        }
        AppButton {
            id: abortButton
            objectName: "abortButton"
            text: "Cancel run"
            iconName: "stop"
            variant: "danger"
            small: true
        }
    }
}
