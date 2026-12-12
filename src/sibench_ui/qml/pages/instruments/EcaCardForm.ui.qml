import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// Req 30 ECA Capture: channels, trigger and capture parameters, Start capture; one plot per channel (drag to
// zoom, double-click to reset) with the trigger and markers A/B; timing measurements; Save CSV.
Card {
    id: root
    width: 1200
    implicitHeight: body.implicitHeight + Theme.headerHeight + 28

    property alias status: status
    property alias channelRepeater: channelRepeater
    property alias triggerCombo: triggerCombo
    property alias edgeControl: edgeControl
    property alias rateField: rateField
    property alias durationField: durationField
    property alias pretriggerField: pretriggerField
    property alias samplesLabel: samplesLabel
    property alias errorLabel: errorLabel
    property alias captureButton: captureButton
    property alias stopButton: stopButton
    property alias progressLabel: progressLabel
    property alias plotRepeater: plotRepeater
    property alias plotsEmpty: plotsEmpty
    property alias markerAField: markerAField
    property alias markerBField: markerBField
    property alias markerLabel: markerLabel
    property alias resetZoomButton: resetZoomButton
    property alias saveButton: saveButton
    property alias measureList: measureList
    property alias analysis: analysis
    // Column widths shared by the measurements header and MeasurementRow; Range takes the rest.
    readonly property var measureColumns: ({ channel: 90, mean: 80, edges: 90, frequency: 90, highTime: 90, firstRise: 90 })
    readonly property int configWidth: 300   // the configuration column, and its wrapped messages

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        CardHeader { title: "ECA capture"; meta: "capture, plot and measure timing signals"; Layout.fillWidth: true }
        RowLayout {
            id: body
            Layout.margins: Theme.s4
            Layout.fillWidth: true
            spacing: 18

            // ---- configuration
            // The wrapped messages below (errors, progress) give the layout a fixed preferred width instead of
            // their own: a wrapped Text's natural width is its whole message on one line, and its height depends
            // on the width it gets. Left to the layout, a long message (e.g. "the result never arrived ...") made
            // width -> wrapped height -> card implicitHeight -> layout -> width feed back into each other, and Qt
            // reported a binding loop on the card's implicitHeight. The column is this wide anyway, so nothing moves.
            ColumnLayout {
                Layout.alignment: Qt.AlignTop
                Layout.preferredWidth: root.configWidth
                Layout.maximumWidth: root.configWidth
                spacing: Theme.s2

                InstrumentStatus { id: status; prefix: "eca"; Layout.fillWidth: true }

                Text { text: "Channels"; font.pixelSize: Theme.fontXs; color: Theme.textMuted; Layout.topMargin: 2 }
                Flow {
                    spacing: 10
                    Layout.fillWidth: true
                    Repeater { id: channelRepeater }
                }

                GridLayout {
                    columns: 2
                    columnSpacing: 10
                    rowSpacing: 6
                    Layout.fillWidth: true
                    Text { text: "Trigger"; font.pixelSize: Theme.fontSm; color: Theme.textMuted; Layout.preferredWidth: 110 }
                    AppComboBox { id: triggerCombo; objectName: "ecaTriggerCombo"; accessibleName: "Trigger"; implicitHeight: 28; Layout.fillWidth: true }
                    Text { text: "Edge"; font.pixelSize: Theme.fontSm; color: Theme.textMuted }
                    SegmentedControl { id: edgeControl; objectName: "ecaEdgeControl"; small: true; model: ["Rising", "Falling", "Either"] }
                    Text { text: "Sample rate (MHz)"; font.pixelSize: Theme.fontSm; color: Theme.textMuted }
                    AppTextField { id: rateField; objectName: "ecaRateField"; mono: true; selectOnFocus: true; placeholderText: "1"; Layout.preferredWidth: 90 }
                    Text { text: "Duration (ms)"; font.pixelSize: Theme.fontSm; color: Theme.textMuted }
                    AppTextField { id: durationField; objectName: "ecaDurationField"; mono: true; selectOnFocus: true; placeholderText: "5"; Layout.preferredWidth: 90 }
                    Text { text: "Pre-trigger (%)"; font.pixelSize: Theme.fontSm; color: Theme.textMuted }
                    AppTextField { id: pretriggerField; objectName: "ecaPretriggerField"; mono: true; selectOnFocus: true; placeholderText: "10"; Layout.preferredWidth: 90 }
                }
                Text { id: samplesLabel; objectName: "ecaSamples"; text: ""; font.pixelSize: Theme.fontXs; color: Theme.textMuted }
                Text { id: errorLabel; objectName: "ecaErrors"; text: ""; visible: text !== ""; font.pixelSize: Theme.fontXs; color: Theme.dangerFg; wrapMode: Text.WordWrap; Layout.fillWidth: true; Layout.preferredWidth: root.configWidth }
                RowLayout {
                    spacing: Theme.s2
                    AppButton { id: captureButton; objectName: "ecaCaptureButton"; text: "Start capture"; iconName: "play"; variant: "run" }
                    AppButton { id: stopButton; objectName: "ecaStopButton"; text: "Stop"; iconName: "stop"; variant: "danger" }
                }
                Text { id: progressLabel; objectName: "ecaProgress"; text: ""; font.pixelSize: Theme.fontXs; color: Theme.textMuted; wrapMode: Text.WordWrap; Layout.fillWidth: true; Layout.preferredWidth: root.configWidth }
            }

            // ---- waveforms and analysis
            ColumnLayout {
                Layout.alignment: Qt.AlignTop
                Layout.fillWidth: true
                spacing: Theme.s2

                EmptyState {
                    id: plotsEmpty
                    objectName: "ecaEmpty"
                    iconName: "chart"
                    title: "No capture yet"
                    body: "Pick channels and a trigger, then Start capture. Drag across a plot to zoom; double-click to zoom out."
                    Layout.fillWidth: true
                    Layout.preferredHeight: 220
                }
                Repeater { id: plotRepeater }

                ColumnLayout {
                    id: analysis
                    spacing: Theme.s2
                    Layout.fillWidth: true
                    RowLayout {
                        spacing: Theme.s2
                        Layout.fillWidth: true
                        Text { text: "Marker A (ms)"; font.pixelSize: Theme.fontSm; color: Theme.textMuted }
                        AppTextField { id: markerAField; objectName: "ecaMarkerAField"; mono: true; selectOnFocus: true; placeholderText: "—"; Layout.preferredWidth: 80 }
                        Text { text: "B (ms)"; font.pixelSize: Theme.fontSm; color: Theme.textMuted }
                        AppTextField { id: markerBField; objectName: "ecaMarkerBField"; mono: true; selectOnFocus: true; placeholderText: "—"; Layout.preferredWidth: 80 }
                        Text { id: markerLabel; objectName: "ecaMarkerText"; text: ""; font.pixelSize: Theme.fontSm; color: Theme.textPrimary; elide: Text.ElideRight; Layout.fillWidth: true }
                        AppButton { id: resetZoomButton; objectName: "ecaResetZoomButton"; text: "Zoom out"; iconName: "refresh"; small: true }
                        AppButton { id: saveButton; objectName: "ecaSaveButton"; text: "Save CSV…"; iconName: "save"; small: true }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 28
                        color: Theme.surface2
                        radius: Theme.radiusSm
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: Theme.s3
                            anchors.rightMargin: Theme.s3
                            spacing: Theme.s3
                            Text { text: "Channel"; font.pixelSize: Theme.fontXs; font.weight: Font.DemiBold; color: Theme.textMuted; Layout.preferredWidth: root.measureColumns.channel }
                            Text { text: "Range"; font.pixelSize: Theme.fontXs; font.weight: Font.DemiBold; color: Theme.textMuted; Layout.fillWidth: true }
                            Text { text: "Mean"; font.pixelSize: Theme.fontXs; font.weight: Font.DemiBold; color: Theme.textMuted; Layout.preferredWidth: root.measureColumns.mean }
                            Text { text: "Rising edges"; font.pixelSize: Theme.fontXs; font.weight: Font.DemiBold; color: Theme.textMuted; Layout.preferredWidth: root.measureColumns.edges }
                            Text { text: "Frequency"; font.pixelSize: Theme.fontXs; font.weight: Font.DemiBold; color: Theme.textMuted; Layout.preferredWidth: root.measureColumns.frequency }
                            Text { text: "High time"; font.pixelSize: Theme.fontXs; font.weight: Font.DemiBold; color: Theme.textMuted; Layout.preferredWidth: root.measureColumns.highTime }
                            Text { text: "First rise"; font.pixelSize: Theme.fontXs; font.weight: Font.DemiBold; color: Theme.textMuted; Layout.preferredWidth: root.measureColumns.firstRise }
                        }
                    }
                    ListView {
                        id: measureList
                        objectName: "ecaMeasurements"
                        interactive: false
                        Layout.fillWidth: true
                        implicitHeight: contentHeight
                    }
                }
            }
        }
    }
}
