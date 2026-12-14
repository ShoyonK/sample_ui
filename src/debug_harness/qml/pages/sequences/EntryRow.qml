import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// One instance in the run order: its number, test class, instance and description. One that won't run (not
// selected in the file) is dimmed and says so; one with a problem shows it under the row.
AbstractButton {
    id: row
    objectName: "entry_" + index
    implicitHeight: content.implicitHeight + Theme.s2 * 2
    hoverEnabled: true
    Accessible.name: model.number + ". " + model.instance
    onClicked: app.sequences.select(index)

    background: Rectangle {
        radius: Theme.radiusSm
        color: model.selected ? Theme.select : row.hovered ? Theme.surface2 : "transparent"
        border.width: row.visualFocus ? 2 : 0
        border.color: Theme.focusRing
    }
    contentItem: ColumnLayout {
        id: content
        spacing: 2
        opacity: model.runs ? 1 : 0.55
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: Theme.s2
            Layout.rightMargin: Theme.s2
            spacing: Theme.s2
            Text {
                Layout.preferredWidth: Theme.px(22)
                text: model.number
                horizontalAlignment: Text.AlignRight
                font.family: Theme.fontMono
                font.pixelSize: Theme.fontXs
                color: Theme.textMuted
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0
                Text {
                    Layout.fillWidth: true
                    text: model.instance
                    elide: Text.ElideMiddle
                    font.family: Theme.fontMono
                    font.pixelSize: Theme.fontSm
                    font.weight: model.selected ? Font.DemiBold : Font.Normal
                    color: Theme.textPrimary
                }
                Text {
                    Layout.fillWidth: true
                    // the notice first, so a long description doesn't push it out of sight
                    text: (model.runs ? "" : "Won't run: not selected in the file · ") + model.test
                          + (model.description !== "" ? " · " + model.description : "")
                    elide: Text.ElideRight
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fontXs
                    color: Theme.textMuted
                }
            }
        }
        Text {
            objectName: "entryProblem_" + index
            Layout.fillWidth: true
            Layout.leftMargin: Theme.s2 + Theme.px(22) + Theme.s2
            Layout.rightMargin: Theme.s2
            visible: model.problem !== ""
            text: model.problem
            wrapMode: Text.WordWrap
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontXs
            color: Theme.dangerFg
        }
    }
}
