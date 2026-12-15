import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// One step of the plan: its number, instance, status and time, what the plan says about it (a simulated
// substitute, the sequence's overrides), and the failure of a failed step.
Rectangle {
    id: row
    objectName: "step_" + model.stepId
    implicitHeight: column.implicitHeight + 12
    radius: Theme.radiusSm
    color: model.status === "running" ? Theme.select : "transparent"

    ColumnLayout {
        id: column
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.leftMargin: Theme.s2
        anchors.rightMargin: Theme.s2
        spacing: 2

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.s2
            Text {
                Layout.preferredWidth: Theme.px(24)
                text: model.ordinal
                font.family: Theme.fontMono
                font.pixelSize: Theme.fontSm
                color: Theme.textMuted
            }
            Text {
                Layout.fillWidth: true
                text: model.instance
                wrapMode: Text.Wrap     // an instance's name is never cut short
                font.family: Theme.fontMono
                font.pixelSize: Theme.fontSm
                color: Theme.textPrimary
            }
            Text {
                text: model.duration
                font.family: Theme.fontMono
                font.pixelSize: Theme.fontXs
                color: Theme.textMuted
            }
            Chip {
                objectName: "stepStatus_" + model.stepId
                text: model.statusText
                tone: model.tone
            }
        }
        Text {
            objectName: "stepNote_" + model.stepId
            Layout.fillWidth: true
            Layout.leftMargin: Theme.px(24) + Theme.s2
            visible: model.note !== ""
            text: model.note
            wrapMode: Text.WordWrap
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontXs
            color: Theme.textMuted
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: Theme.px(24) + Theme.s2
            visible: model.failure !== ""
            spacing: Theme.s2
            Text {
                Layout.fillWidth: true
                text: model.failure
                wrapMode: Text.WordWrap
                font.family: Theme.fontMono
                font.pixelSize: Theme.fontXs
                color: model.failed ? Theme.dangerFg : Theme.textMuted
            }
            IconButton {
                objectName: "copyFailure_" + model.stepId
                Layout.alignment: Qt.AlignTop
                visible: model.failed
                iconName: "copy"
                tip: "Copy the failure, with its traceback's place in the run log"
                onClicked: app.run.copyFailure(model.stepId)
            }
        }
    }
}
