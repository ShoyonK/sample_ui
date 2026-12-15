import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0
import "../tests"

// The Sequences page, laid out as the client's Sequencer: the instance tree to add from on the left; on the right
// the open sequence's run order, and the selected instance's XML below it, which can be popped out into its own
// window (H-SEQ-2, section 9.3). The run order is as tall as its instances, up to a limit, and the XML has the
// rest; dragging the split between them sets that limit. Run Sequence runs it in the open session;
// Run once in a session of its own.
Item {
    id: root

    property alias collapseButton: collapseButton
    property alias addButton: addButton
    property alias treeView: treeView
    property alias sequenceBox: sequenceBox
    property alias newButton: newButton
    property alias saveAsButton: saveAsButton
    property alias deleteButton: deleteButton
    property alias emptyState: emptyState
    property alias orderPane: orderPane
    property alias countLabel: countLabel
    property alias problemChip: problemChip
    property alias entryList: entryList
    property alias removeButton: removeButton
    property alias upButton: upButton
    property alias downButton: downButton
    property alias clearButton: clearButton
    property alias fileConditionLabel: fileConditionLabel
    property alias fileProblemsLabel: fileProblemsLabel
    property alias conditionLabel: conditionLabel
    property alias runOnceButton: runOnceButton
    property alias runSequenceButton: runSequenceButton
    property alias xmlPane: xmlPane
    property alias orderCard: orderCard
    property alias split: split

    RowLayout {
        anchors.fill: parent
        anchors.margins: Theme.s4
        spacing: Theme.s3

        Card {
            Layout.fillHeight: true
            Layout.preferredWidth: Math.min(Math.max(260, Theme.px(340)), root.width * 0.3)

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Theme.s3
                spacing: Theme.s2

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        Layout.fillWidth: true
                        text: "Instances"
                        elide: Text.ElideRight
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontHeading
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    AppButton {
                        id: collapseButton
                        objectName: "sequenceCollapseButton"
                        text: "Collapse All"
                        small: true
                    }
                }
                ListView {
                    id: treeView
                    objectName: "sequenceTree"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: AppScrollBar { }
                    delegate: SequenceTreeRow {
                        width: treeView.width
                    }
                }
                AppButton {
                    id: addButton
                    objectName: "addSelectedButton"
                    Layout.fillWidth: true
                    text: "Add Selected"
                    iconName: "add"
                }
            }
        }

        SplitView {
            id: split
            objectName: "sequenceSplit"
            Layout.fillWidth: true
            Layout.fillHeight: true
            orientation: Qt.Vertical
            // a gap the size of the page's spacing, to drag
            handle: Item {
                id: splitHandle
                objectName: "sequenceSplitHandle"
                implicitHeight: Theme.s3
                ToolTip.visible: SplitHandle.hovered && !SplitHandle.pressed
                ToolTip.delay: 600
                ToolTip.text: "Drag to set how tall the run order can grow"
                // a grip, shown on hover, so the gap reads as something to drag
                Rectangle {
                    anchors.centerIn: parent
                    width: Theme.px(36)
                    height: 3
                    radius: 1.5
                    color: Theme.borderStrong
                    opacity: splitHandle.SplitHandle.hovered || splitHandle.SplitHandle.pressed ? 1 : 0
                }
            }

            Card {
                id: orderCard
                objectName: "sequenceOrderCard"
                // as tall as its contents (one row per instance), up to the limit; past it, the list scrolls
                readonly property real fitHeight: orderColumn.implicitHeight + 2 * Theme.s3
                // the limit is a share of the split, so it follows the window; a drag on the split sets it
                property real share: 0.55
                readonly property real limit: split.height * share
                SplitView.preferredHeight: Math.min(fitHeight, limit)
                SplitView.minimumHeight: Math.min(fitHeight, Math.max(160, Theme.px(160)))

                ColumnLayout {
                    id: orderColumn
                    anchors.fill: parent
                    anchors.margins: Theme.s3
                    spacing: Theme.s2

                    // the picker, and its buttons beside it or, when the page is narrow, under it
                    Flow {
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        AppComboBox {
                            id: sequenceBox
                            objectName: "sequenceBox"
                            width: Math.max(Theme.px(160), parent.width - buttons.implicitWidth - Theme.s2)
                            accessibleName: "Sequence"
                            model: ["Debug_Sequence"]
                        }
                        Row {
                        id: buttons
                        spacing: Theme.s2
                        AppButton {
                            id: newButton
                            objectName: "newSequenceButton"
                            text: "New…"
                            small: true
                        }
                        AppButton {
                            id: saveAsButton
                            objectName: "saveAsSequenceButton"
                            text: "Save As…"
                            small: true
                        }
                        AppButton {
                            id: deleteButton
                            objectName: "deleteSequenceButton"
                            text: "Delete"
                            iconName: "delete"
                            small: true
                        }
                        }
                    }

                    EmptyState {
                        id: emptyState
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        iconName: "list"
                        title: "No sequence open"
                        body: "Make one with New…, or choose a saved one."
                    }

                    ColumnLayout {
                        id: orderPane
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: Theme.s2

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: Theme.s2
                            Text {
                                text: "Run order"
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontSm
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            Text {
                                id: countLabel
                                objectName: "sequenceCount"
                                Layout.fillWidth: true
                                text: "3 instances"
                                elide: Text.ElideRight
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontXs
                                color: Theme.textMuted
                            }
                            Chip {
                                id: problemChip
                                objectName: "sequenceProblemChip"
                                text: "1 problem"
                                tone: "danger"
                            }
                        }
                        ListView {
                            id: entryList
                            objectName: "entryList"
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.preferredHeight: contentHeight
                            clip: true
                            spacing: 1
                            boundsBehavior: Flickable.StopAtBounds
                            ScrollBar.vertical: AppScrollBar { }
                            delegate: EntryRow {
                                width: entryList.width
                            }
                        }
                        Text {
                            id: fileConditionLabel
                            objectName: "fileConditionNote"
                            Layout.fillWidth: true
                            text: "The file also has its own conditions."
                            wrapMode: Text.WordWrap
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fontXs
                            color: Theme.textMuted
                        }
                        Text {
                            id: fileProblemsLabel
                            objectName: "fileProblems"
                            Layout.fillWidth: true
                            text: "A problem with the file"
                            wrapMode: Text.WordWrap
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fontXs
                            color: Theme.dangerFg
                        }
                    }

                    Text {
                        id: conditionLabel
                        objectName: "sequenceConditionLabel"
                        Layout.fillWidth: true
                        text: "Runs at 25 °C (simulated chamber), from the configuration"
                        wrapMode: Text.WordWrap
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontXs
                        color: Theme.textMuted
                    }
                    // the run order's buttons on the left, the run buttons on the right, in one row
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        Flow {
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignVCenter
                            visible: orderPane.visible
                            spacing: Theme.s2
                            AppButton {
                                id: removeButton
                                objectName: "removeEntryButton"
                                text: "Remove"
                                small: true
                            }
                            AppButton {
                                id: upButton
                                objectName: "moveUpButton"
                                text: "Move Up"
                                iconName: "up"
                                small: true
                            }
                            AppButton {
                                id: downButton
                                objectName: "moveDownButton"
                                text: "Move Down"
                                iconName: "down"
                                small: true
                            }
                            AppButton {
                                id: clearButton
                                objectName: "clearEntriesButton"
                                text: "Clear"
                                iconName: "erase"
                                small: true
                            }
                        }
                        Item {
                            Layout.fillWidth: true
                            visible: !orderPane.visible
                        }
                        AppButton {
                            id: runOnceButton
                            objectName: "sequenceRunOnceButton"
                            text: "Run once"
                        }
                        AppButton {
                            id: runSequenceButton
                            objectName: "runSequenceButton"
                            text: "Run Sequence"
                            iconName: "play"
                            variant: "primary"
                        }
                    }
                }
            }
            Card {
                id: xmlPane
                objectName: "sequenceXmlPane"
                SplitView.fillHeight: true
                SplitView.minimumHeight: Math.max(160, Theme.px(160))
            }
        }
    }
}
