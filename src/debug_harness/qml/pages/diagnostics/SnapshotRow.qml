import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0

// One line of the snapshot: a section's title, an Information / Value row, or why a section is empty.
Item {
    id: row
    implicitHeight: content.implicitHeight + (model.kind === "section" ? Theme.s3 : Theme.s1)

    RowLayout {
        id: content
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.bottomMargin: model.kind === "section" ? Theme.s1 : 0
        spacing: Theme.s3
        Text {
            Layout.fillWidth: model.kind !== "row"
            Layout.preferredWidth: model.kind === "row" ? Math.min(Theme.px(190), row.width * 0.4) : -1
            text: model.label
            wrapMode: Text.WordWrap
            font.family: Theme.fontUi
            font.pixelSize: model.kind === "section" ? Theme.fontSm : Theme.fontXs
            font.weight: model.kind === "section" ? Font.DemiBold : Font.Normal
            font.italic: model.kind === "note"
            color: model.kind === "section" ? Theme.textPrimary : Theme.textMuted
        }
        Text {
            Layout.fillWidth: true
            visible: model.kind === "row"
            text: model.value
            wrapMode: Text.WrapAnywhere
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontXs
            color: Theme.textPrimary
        }
    }
}
