import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0

// One thing the plan will do: a label and its value ("Temperature", "25 °C, soak 10 min").
RowLayout {
    objectName: "fact_" + model.label
    spacing: Theme.s3

    Text {
        Layout.preferredWidth: Theme.px(96)
        Layout.alignment: Qt.AlignTop
        text: model.label
        font.family: Theme.fontUi
        font.pixelSize: Theme.fontSm
        color: Theme.textMuted
    }
    Text {
        Layout.fillWidth: true
        text: model.value
        wrapMode: Text.Wrap
        font.family: Theme.fontUi
        font.pixelSize: Theme.fontSm
        color: Theme.textPrimary
    }
}
