import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// The Tests page: the workspace's instances as a tree, the chosen instance's XML with its problems, and
// Run Test (in the open session) or Run once (H-WS-2, H-UI-6, H-RUN-1).
Item {
    id: root

    property alias rootLabel: rootLabel
    property alias collapseButton: collapseButton
    property alias treeView: treeView
    property alias emptyState: emptyState
    property alias detail: detail
    property alias nameLabel: nameLabel
    property alias metaLabel: metaLabel
    property alias problemChip: problemChip
    property alias problemsList: problemsList
    property alias fileNotice: fileNotice
    property alias fileNoticeLabel: fileNoticeLabel
    property alias reloadFileButton: reloadFileButton
    property alias overwriteButton: overwriteButton
    property alias editor: editor
    property alias revertButton: revertButton
    property alias conditionLabel: conditionLabel
    property alias runOnceButton: runOnceButton
    property alias runTestButton: runTestButton

    RowLayout {
        anchors.fill: parent
        anchors.margins: Theme.s4
        spacing: Theme.s3

        Card {
            Layout.fillHeight: true
            // a third of the page at most: the XML and the run buttons need the rest, down to 1100 px at 150 %
            Layout.preferredWidth: Math.min(Math.max(300, Theme.px(380)), root.width * 0.35)

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Theme.s3
                spacing: Theme.s2

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: "Instances"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontHeading
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    Item {
                        Layout.fillWidth: true
                    }
                    AppButton {
                        id: collapseButton
                        objectName: "collapseAllButton"
                        text: "Collapse All"
                        small: true
                    }
                }
                Text {
                    id: rootLabel
                    Layout.fillWidth: true
                    text: "C:\\bench\\workspaces\\six_rf_workspace"
                    elide: Text.ElideMiddle
                    font.family: Theme.fontMono
                    font.pixelSize: Theme.fontXs
                    color: Theme.textMuted
                }
                ListView {
                    id: treeView
                    objectName: "instanceTree"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: AppScrollBar { }
                    delegate: TreeRow {
                        width: treeView.width
                    }
                }
            }
        }

        Card {
            Layout.fillWidth: true
            Layout.fillHeight: true

            EmptyState {
                id: emptyState
                anchors.centerIn: parent
                iconName: "flask"
                title: "Choose an instance"
                body: "Its XML opens here, ready to edit and run."
            }

            ColumnLayout {
                id: detail
                anchors.fill: parent
                anchors.margins: Theme.s4
                spacing: Theme.s2

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        id: nameLabel
                        objectName: "instanceName"
                        Layout.fillWidth: true
                        text: "T.GpPmonTest.01.LPW.0001.0000.0000.0000"
                        elide: Text.ElideRight
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fontHeading
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    Chip {
                        id: problemChip
                        objectName: "problemChip"
                        text: "1 problem"
                        tone: "danger"
                    }
                }
                Text {
                    id: metaLabel
                    Layout.fillWidth: true
                    text: "GpPmonTest · DUT LPW · tests\\series_six\\gp_test_suite\\GpPmonTest"
                    elide: Text.ElideRight
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fontXs
                    color: Theme.textMuted
                }
                RowLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: Theme.s2
                    Text {
                        text: "Test Instance XML"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontSm
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    Item {
                        Layout.fillWidth: true
                    }
                    AppButton {
                        id: revertButton
                        objectName: "revertButton"
                        text: "Revert"
                        iconName: "refresh"
                        small: true
                    }
                }
                Rectangle {
                    id: fileNotice
                    objectName: "fileNotice"
                    Layout.fillWidth: true
                    implicitHeight: noticeRow.implicitHeight + Theme.s2 * 2
                    radius: Theme.radius
                    color: Theme.warnBg
                    RowLayout {
                        id: noticeRow
                        anchors.fill: parent
                        anchors.margins: Theme.s2
                        spacing: Theme.s2
                        Text {
                            id: fileNoticeLabel
                            objectName: "fileNoticeLabel"
                            Layout.fillWidth: true
                            text: "This file changed on disk since you opened it. Reload it (your edits are lost) or overwrite it with your edits."
                            wrapMode: Text.WordWrap
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fontXs
                            color: Theme.warnFg
                        }
                        AppButton {
                            id: reloadFileButton
                            objectName: "reloadFileButton"
                            text: "Reload"
                            small: true
                        }
                        AppButton {
                            id: overwriteButton
                            objectName: "overwriteButton"
                            text: "Overwrite"
                            small: true
                        }
                    }
                }
                CodeEditor {
                    id: editor
                    objectName: "instanceEditor"
                    accessibleName: "Test instance XML"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                }
                ListView {
                    id: problemsList
                    objectName: "problemsList"
                    Layout.fillWidth: true
                    // many problems scroll here instead of squeezing the editor away
                    Layout.preferredHeight: Math.min(contentHeight, Theme.px(110))
                    visible: count > 0
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: AppScrollBar { }
                    delegate: Text {
                        width: ListView.view.width
                        text: (model.line > 0 ? "Line " + model.line + ": " : "") + model.message
                        wrapMode: Text.WordWrap
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontXs
                        color: Theme.dangerFg
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: Theme.s2
                    spacing: Theme.s2
                    // the two notes stack and shorten; the buttons always keep their room
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: Theme.s2
                            Icon {
                                name: "info"
                                size: 13
                            }
                            Text {
                                Layout.fillWidth: true
                                text: "Changes are saved automatically before execution."
                                elide: Text.ElideRight
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontXs
                                color: Theme.textMuted
                            }
                        }
                        Text {
                            id: conditionLabel
                            objectName: "conditionLabel"
                            Layout.fillWidth: true
                            text: "At 25 °C (simulated chamber), from Setup"
                            elide: Text.ElideRight
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fontXs
                            color: Theme.textMuted
                        }
                    }
                    AppButton {
                        id: runOnceButton
                        objectName: "runOnceButton"
                        text: "Run once"
                    }
                    AppButton {
                        id: runTestButton
                        objectName: "runTestButton"
                        text: "Run Test"
                        iconName: "play"
                        variant: "primary"
                    }
                }
            }
        }
    }
}
