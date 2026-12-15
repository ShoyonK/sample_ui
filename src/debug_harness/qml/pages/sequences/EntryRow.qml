import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// One instance in the run order: its number, instance, then test class and description beside it, or under it when
// there isn't the room. The instance is never cut short: a name wider than the row wraps. One that won't run (not
// selected in the file) is dimmed and says so; one with a problem shows it under the row.
AbstractButton {
    id: row
    objectName: "entry_" + index
    implicitHeight: content.implicitHeight + Theme.s1 * 2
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
                Layout.alignment: Qt.AlignTop
                topPadding: Math.max(0, nameMetrics.ascent - numberMetrics.ascent)
                text: model.number
                horizontalAlignment: Text.AlignRight
                font.family: Theme.fontMono
                font.pixelSize: Theme.fontXs
                color: Theme.textMuted
            }
            Flow {
                id: line
                Layout.fillWidth: true
                spacing: Theme.s2
                Text {
                    id: nameText
                    width: Math.min(implicitWidth, line.width)
                    text: model.instance
                    wrapMode: Text.Wrap
                    font.family: Theme.fontMono
                    font.pixelSize: Theme.fontSm
                    font.weight: model.selected ? Font.DemiBold : Font.Normal
                    color: Theme.textPrimary
                }
                Text {
                    width: Math.min(implicitWidth, line.width)
                    // on the instance's baseline when it's beside it; under it, no more than the Flow's spacing
                    topPadding: y === 0 ? Math.max(0, nameMetrics.ascent - detailMetrics.ascent) : 0
                    // the notice first, where it's seen
                    text: (model.runs ? "" : "Won't run: not selected in the file · ") + model.test
                          + (model.description !== "" ? " · " + model.description : "")
                    wrapMode: Text.Wrap
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fontXs
                    color: Theme.textMuted
                }
            }
        }
        FontMetrics {
            id: nameMetrics
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontSm
        }
        FontMetrics {
            id: numberMetrics
            font.family: Theme.fontMono
            font.pixelSize: Theme.fontXs
        }
        FontMetrics {
            id: detailMetrics
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontXs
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
