import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0
import "../tests"

// The Sequences page: the instance tree to add from, the open sequence's run order, and the selected
// instance's XML (H-SEQ-2, section 9.3). Run Sequence runs it in the open session; Run once in a session of its own.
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
    property alias xmlName: xmlName
    property alias xmlEmpty: xmlEmpty
    property alias editor: editor
    property alias revertButton: revertButton
    property alias problemsList: problemsList

    RowLayout {
        anchors.fill: parent
        anchors.margins: Theme.s4
        spacing: Theme.s3

        Card {
            Layout.fillHeight: true
            Layout.preferredWidth: Math.min(Math.max(240, Theme.px(320)), root.width * 0.25)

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

        Card {
            Layout.fillWidth: true
            Layout.fillHeight: true

            ColumnLayout {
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
                        clip: true
                        spacing: 2
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: AppScrollBar { }
                        delegate: EntryRow {
                            width: entryList.width
                        }
                    }
                    Flow {
                        Layout.fillWidth: true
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
                    Layout.topMargin: Theme.s2
                    text: "Runs at 25 °C (simulated chamber), from the configuration"
                    wrapMode: Text.WordWrap
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fontXs
                    color: Theme.textMuted
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Item {
                        Layout.fillWidth: true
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
            Layout.fillHeight: true
            // the XML gives way first when the page is narrow
            Layout.preferredWidth: root.width * (root.width < Theme.px(1100) ? 0.28 : 0.34)

            EmptyState {
                id: xmlEmpty
                anchors.centerIn: parent
                width: parent.width - Theme.s4 * 2
                iconName: "code"
                title: "No instance selected"
                body: "Select one in the run order to see and edit its XML."
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Theme.s3
                spacing: Theme.s2
                visible: !xmlEmpty.visible

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        id: xmlName
                        objectName: "sequenceXmlName"
                        Layout.fillWidth: true
                        text: "T.GpPmonTest.01.LPW.0001.0000.0000.0000"
                        elide: Text.ElideMiddle
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fontSm
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    AppButton {
                        id: revertButton
                        objectName: "sequenceRevertButton"
                        text: "Revert"
                        iconName: "refresh"
                        small: true
                    }
                }
                CodeEditor {
                    id: editor
                    objectName: "sequenceEditor"
                    accessibleName: "Test instance XML"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                }
                ListView {
                    id: problemsList
                    objectName: "sequenceXmlProblems"
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.min(contentHeight, Theme.px(90))
                    visible: count > 0
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: AppScrollBar { }
                    signal lineChosen(int line)
                    delegate: ProblemRow {
                        width: ListView.view.width
                    }
                }
            }
        }
    }
}
