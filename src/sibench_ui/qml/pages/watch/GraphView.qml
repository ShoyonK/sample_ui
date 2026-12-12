import QtQuick 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// One logged field's plot, filling its own window. Shares recording and zoom with the data logger.
Card {
    id: root
    property string fieldName: ""
    readonly property var vm: app.logger
    property int matches: 0

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        CardHeader {
            title: root.fieldName
            monoTitle: true
            meta: root.vm.recording ? "recording" : "stopped"
            Layout.fillWidth: true
            AppButton {
                objectName: "graphResetZoom"
                text: "Reset zoom"
                small: true
                visible: root.vm.zoomStart >= 0
                onClicked: root.vm.resetZoom()
            }
            AppButton {
                objectName: "graphRecordButton"
                text: root.vm.recording ? "Stop" : "Start"
                iconName: root.vm.recording ? "stop" : "play"
                small: true
                enabled: root.vm.recording || root.vm.fieldCount > 0
                onClicked: root.vm.toggleRecording()
            }
        }
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: Theme.s3
            Repeater {
                model: root.vm.series
                delegate: ColumnLayout {
                    id: series
                    // A row is updated in place when the list changes but keeps its length (one field removed and
                    // another added), so whether it's this window's field can change after it's made: counted
                    // only on create and destroy, the window went blank or showed "Not logged" over a live plot.
                    readonly property bool mine: model.name === root.fieldName
                    // Whether this row is in root.matches now. The binding's first value can fire onMineChanged
                    // and onCompleted both, counting it twice: then removing it left matches at 1 and the window
                    // never showed "Not logged". Each row adds itself once at most, whatever fires.
                    property bool counted: false
                    function recount() {
                        if (mine !== counted) {
                            counted = mine
                            root.matches += mine ? 1 : -1
                        }
                    }
                    onMineChanged: recount()
                    visible: mine
                    anchors.fill: parent
                    spacing: 6
                    Component.onCompleted: recount()
                    Component.onDestruction: if (counted) root.matches -= 1
                    Text {
                        // a field the DUT's chip lacks: the same quiet note as its row, not a big value
                        text: model.lastText
                        font.family: model.available ? Theme.fontMono : Theme.fontUi
                        font.pixelSize: model.available ? Theme.fontXl : Theme.fontMd
                        font.weight: model.available ? Font.DemiBold : Font.Normal
                        font.italic: !model.available
                        color: model.available ? Theme.infoFg : Theme.textMuted
                    }
                    TimePlot {
                        objectName: "graphPlot_" + model.name
                        visible: model.available
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        samples: model.samples
                        points: model.points
                        xMin: root.vm.zoomStart
                        xMax: root.vm.zoomEnd
                        yLabel: model.unit ? model.unit : model.name.split(".").pop()
                        onZoomRequested: root.vm.zoomTo(from, to)
                        onResetRequested: root.vm.resetZoom()
                    }
                }
            }
            EmptyState {
                objectName: "graphNotLogged"
                anchors.centerIn: parent
                visible: root.matches === 0
                iconName: "chart"
                title: "Not logged any more"
                body: root.fieldName + " was removed from the data logger. Add it again to see its graph here."
            }
        }
    }
}
