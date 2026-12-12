import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0

// The rails table's column titles; widths match RailRow.
RowLayout {
    spacing: Theme.s2
    Repeater {
        model: [["Rail", 1.4], ["Channel", 0.8], ["Voltage (V)", 1], ["Current limit (A)", 1], ["On", 0.4]]
        delegate: Text {
            Layout.fillWidth: true
            Layout.preferredWidth: modelData[1] * 100
            text: modelData[0]
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontXs
            color: Theme.textMuted
        }
    }
}
