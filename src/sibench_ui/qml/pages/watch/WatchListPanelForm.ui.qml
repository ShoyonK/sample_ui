import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// Req 18 Watch List: refresh rate and Live | Paused, then actions. Selection actions appear only while rows are
// selected, so the toolbar shows what applies now. Can open in its own window.
Card {
    id: root
    width: 1000
    height: 760

    property alias intervalField: intervalField
    property alias liveToggle: liveToggle
    property alias densityToggle: densityToggle
    property alias selectionGroup: selectionGroup
    property alias selectionLabel: selectionLabel
    property alias refreshButton: refreshButton
    property alias addAllButton: addAllButton
    property alias addSelectedButton: addSelectedButton
    property alias deleteSelectedButton: deleteSelectedButton
    property alias clearButton: clearButton
    property alias popOutButton: popOutButton
    property alias list: list
    property alias emptyState: emptyState
    property string widestValue: ""
    property bool largeDensity: false

    // Measure the widest watched value so binary values fit in the Value column without bleeding into Enum.
    TextMetrics {
        id: valueMetrics
        font.family: Theme.fontMono
        font.pixelSize: root.largeDensity ? Theme.fontXl : Theme.fontSm
        font.weight: root.largeDensity ? Font.DemiBold : Font.Normal
        text: root.widestValue
    }
    readonly property real valueColWidth: Math.max(100, Theme.px(100), Math.ceil(valueMetrics.advanceWidth) + 20)
    readonly property real restMinWidth: 560
    readonly property real rowWidth: Math.max(list.width, 52 + valueColWidth + restMinWidth)
    readonly property real restWidth: Math.max(restMinWidth, rowWidth - 52 - valueColWidth)
    readonly property var columnWidths: ({
        name: restWidth * 0.36, value: valueColWidth, enumName: restWidth * 0.16,
        calc: restWidth * 0.20, changed: restWidth * 0.12, trend: restWidth * 0.16
    })

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        CardHeader {
            title: "Watch list"
            Layout.fillWidth: true
            Text { text: "Every"; height: 24; verticalAlignment: Text.AlignVCenter; font.pixelSize: Theme.fontSm; color: Theme.textMuted }
            AppTextField {
                id: intervalField
                objectName: "watchIntervalField"
                Accessible.name: "Refresh interval in seconds"
                mono: true
                selectOnFocus: true
                width: 64
                implicitHeight: 24
                text: "1.0"
            }
            Text { text: "s"; height: 24; verticalAlignment: Text.AlignVCenter; font.pixelSize: Theme.fontSm; color: Theme.textMuted }
            SegmentedControl { id: liveToggle; objectName: "watchLiveToggle"; small: true; model: ["Live", "Paused"]; tones: ["ok", ""]; invites: [true, false]; currentIndex: 1 }
            AppButton { id: refreshButton; objectName: "watchRefreshButton"; text: "Refresh once"; iconName: "refresh"; small: true }
            Rectangle { width: 1; height: 18; y: 3; color: Theme.border }
            Row {
                id: selectionGroup
                spacing: Theme.s2
                Text { id: selectionLabel; text: "2 selected"; font.pixelSize: Theme.fontSm; color: Theme.textPrimary; anchors.verticalCenter: parent.verticalCenter }
                AppButton { id: addSelectedButton; objectName: "watchAddSelectedButton"; text: "Add to logger"; iconName: "chart"; small: true }
                AppButton { id: deleteSelectedButton; objectName: "watchDeleteSelectedButton"; text: "Remove"; iconName: "delete"; small: true; variant: "danger" }
            }
            AppButton { id: addAllButton; objectName: "watchAddAllButton"; text: "Add all to logger"; iconName: "chart"; small: true }
            IconButton { id: densityToggle; objectName: "watchDensityToggle"; iconName: "textSize"; tip: "Large values, readable from the bench" }
            IconButton { id: clearButton; objectName: "watchClearButton"; iconName: "delete"; tip: "Clear all" }
            IconButton { id: popOutButton; objectName: "watchPopOutButton"; iconName: "export"; tip: "Open the watch list in its own window" }
        }

        Item {
            Layout.fillWidth: true
            implicitHeight: 30
            clip: true
            Row {
                x: Theme.s3 - list.contentX
                height: 30
                Repeater {
                    model: [{ t: "Register / field", w: root.columnWidths.name }, { t: "Value", w: root.columnWidths.value },
                            { t: "Enum", w: root.columnWidths.enumName }, { t: "Calculated", w: root.columnWidths.calc },
                            { t: "Changed", w: root.columnWidths.changed }, { t: "Trend", w: root.columnWidths.trend }]
                    delegate: Text {
                        width: modelData.w
                        height: 30
                        text: modelData.t
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                        font.pixelSize: Theme.fontXs
                        font.weight: Font.DemiBold
                        color: Theme.textMuted
                    }
                }
            }
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }

        ListView {
            id: list
            objectName: "watchList"
            clip: true
            Layout.fillWidth: true
            Layout.fillHeight: true
            boundsBehavior: Flickable.StopAtBounds
            contentWidth: root.rowWidth
            flickableDirection: Flickable.AutoFlickIfNeeded
            ScrollBar.vertical: AppScrollBar {}
            ScrollBar.horizontal: AppScrollBar {}
            delegate: WatchRow { columnWidths: root.columnWidths; rowWidth: root.rowWidth }

            EmptyState {
                id: emptyState
                anchors.centerIn: parent
                visible: false
                iconName: "eye"
                title: "Nothing watched yet"
                body: "Use the eye button on a field in the register view to watch it here. Double-click a value to write it; Ctrl or Shift selects several rows."
            }
        }
    }
}
