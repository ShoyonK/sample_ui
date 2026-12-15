import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// The Diagnostics page (H-DIAG-1..4, section 9.3): the snapshot as Information / Value rows with Take Snapshot,
// Copy All and Export…; the firmware with Refresh; the modules the last run imported.
Item {
    id: root

    property alias takeButton: takeButton
    property alias copyButton: copyButton
    property alias exportButton: exportButton
    property alias takenLabel: takenLabel
    property alias snapshotEmpty: snapshotEmpty
    property alias snapshotList: snapshotList
    property alias firmwareNote: firmwareNote
    property alias firmwareRows: firmwareRows
    property alias firmwareStatus: firmwareStatus
    property alias changedFiles: changedFiles
    property alias targetLabel: targetLabel
    property alias refreshMessage: refreshMessage
    property alias refreshButton: refreshButton
    property alias modulesTitle: modulesTitle
    property alias modulesSummary: modulesSummary
    property alias modulesNote: modulesNote
    property alias modulesList: modulesList

    RowLayout {
        anchors.fill: parent
        anchors.margins: Theme.s4
        spacing: Theme.s3

        Card {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: 5

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Theme.s3
                spacing: Theme.s2

                Flow {
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        height: takeButton.height
                        verticalAlignment: Text.AlignVCenter
                        text: "Snapshot"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontHeading
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    Text {
                        id: takenLabel
                        objectName: "takenLabel"
                        height: takeButton.height
                        verticalAlignment: Text.AlignVCenter
                        text: "Taken at 14:02:31"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontXs
                        color: Theme.textMuted
                    }
                    AppButton {
                        id: takeButton
                        objectName: "takeSnapshotButton"
                        text: "Take Snapshot"
                        iconName: "refresh"
                        small: true
                    }
                    AppButton {
                        id: copyButton
                        objectName: "copySnapshotButton"
                        text: "Copy All"
                        iconName: "copy"
                        small: true
                    }
                    AppButton {
                        id: exportButton
                        objectName: "exportSnapshotButton"
                        text: "Export…"
                        iconName: "export"
                        small: true
                    }
                }

                EmptyState {
                    id: snapshotEmpty
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    iconName: "pulse"
                    title: "No snapshot yet"
                    body: "Take one to see the workspace, configuration, DUT, session and instruments."
                }

                ListView {
                    id: snapshotList
                    objectName: "snapshotList"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: AppScrollBar { }
                    delegate: SnapshotRow {
                        width: snapshotList.width
                    }
                }
            }
        }

        // firmware and modules: scrolls when the window is too short for both
        ScrollView {
            id: sideScroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: 4
            clip: true
            contentWidth: availableWidth
            ScrollBar.vertical: AppScrollBar { }

        ColumnLayout {
            width: sideScroll.availableWidth
            height: Math.max(sideScroll.availableHeight, firmwareCard.Layout.preferredHeight + spacing + Theme.px(200))
            spacing: Theme.s3

            Card {
                id: firmwareCard
                Layout.fillWidth: true
                Layout.preferredHeight: firmwareColumn.implicitHeight + Theme.s3 * 2

                ColumnLayout {
                    id: firmwareColumn
                    anchors.fill: parent
                    anchors.margins: Theme.s3
                    spacing: Theme.s2

                    Text {
                        text: "Firmware"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontHeading
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    Text {
                        id: firmwareNote
                        objectName: "firmwareNote"
                        Layout.fillWidth: true
                        text: "Not available: no session is open"
                        wrapMode: Text.WordWrap
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontSm
                        color: Theme.textMuted
                    }
                    Repeater {
                        id: firmwareRows
                        model: [{"label": "Platform", "value": "EFR32xG24"}]
                        delegate: RowLayout {
                            Layout.fillWidth: true
                            spacing: Theme.s2
                            Text {
                                Layout.preferredWidth: Theme.px(90)
                                text: modelData.label
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontSm
                                color: Theme.textMuted
                            }
                            Text {
                                Layout.fillWidth: true
                                text: modelData.value
                                wrapMode: Text.Wrap     // names and paths are never cut short
                                font.family: Theme.fontMono
                                font.pixelSize: Theme.fontSm
                                color: Theme.textPrimary
                            }
                        }
                    }
                    Text {
                        id: firmwareStatus
                        objectName: "firmwareStatus"
                        Layout.fillWidth: true
                        text: "Unchanged since the session loaded it"
                        wrapMode: Text.WordWrap
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontSm
                        color: Theme.textPrimary
                    }
                    Repeater {
                        id: changedFiles
                        model: ["bindings/rail_lib.py"]
                        delegate: Text {
                            Layout.fillWidth: true
                            Layout.leftMargin: Theme.s3
                            text: modelData
                            wrapMode: Text.Wrap     // names and paths are never cut short
                            font.family: Theme.fontMono
                            font.pixelSize: Theme.fontXs
                            color: Theme.warnFg
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            Text {
                                id: targetLabel
                                objectName: "refreshTarget"
                                Layout.fillWidth: true
                                text: "LAB-FAKE-01 · position 1 · EFR32"
                                elide: Text.ElideRight
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontXs
                                color: Theme.textMuted
                            }
                            Text {
                                id: refreshMessage
                                objectName: "refreshMessage"
                                Layout.fillWidth: true
                                text: "Reloading the firmware and bindings"
                                elide: Text.ElideRight
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontXs
                                color: Theme.textPrimary
                            }
                        }
                        AppButton {
                            id: refreshButton
                            objectName: "refreshFirmwareButton"
                            text: "Refresh Firmware"
                            iconName: "sync"
                        }
                    }
                }
            }

            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: Theme.px(200)

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: Theme.s3
                    spacing: Theme.s2

                    Text {
                        id: modulesTitle
                        objectName: "modulesTitle"
                        Layout.fillWidth: true
                        text: "Imported by Run of Bring-up"
                        wrapMode: Text.Wrap     // it can name an instance: never cut short
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontHeading
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    Text {
                        id: modulesSummary
                        objectName: "modulesSummary"
                        Layout.fillWidth: true
                        text: "3 modules, 1 in the reload folders"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontXs
                        color: Theme.textMuted
                    }
                    Text {
                        id: modulesNote
                        objectName: "modulesNote"
                        Layout.fillWidth: true
                        text: "No run yet: run a test to see what its code imports"
                        wrapMode: Text.WordWrap
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontSm
                        color: Theme.textMuted
                    }
                    ListView {
                        id: modulesList
                        objectName: "modulesList"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: Theme.s1
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: AppScrollBar { }
                        delegate: ModuleRow {
                            width: modulesList.width
                        }
                    }
                }
            }
        }
    }
    }
}
