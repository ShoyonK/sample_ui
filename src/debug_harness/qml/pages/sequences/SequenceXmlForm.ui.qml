import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0
import "../tests"

// The selected entry's instance XML on the Sequences page, below the run order or in its own window (H-SEQ-2).
Item {
    id: root
    width: 900
    height: 360

    property alias xmlName: xmlName
    property alias popButton: popButton
    property alias revertButton: revertButton
    property alias xmlEmpty: xmlEmpty
    property alias editorColumn: editorColumn
    property alias editor: editor
    property alias problemsList: problemsList

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.s3
        spacing: Theme.s2

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.s2
            Text {
                id: xmlName
                objectName: "sequenceXmlName"
                Layout.fillWidth: true
                text: "T.GpPmonTest.01.LPW.0001.0000.0000.0000"
                wrapMode: Text.Wrap     // an instance's name is never cut short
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
            IconButton {
                id: popButton
                objectName: "sequenceXmlPopOutButton"
                iconName: "export"
                tip: "Open in its own window"
            }
        }
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            EmptyState {
                id: xmlEmpty
                anchors.centerIn: parent
                width: parent.width - Theme.s4 * 2
                iconName: "code"
                title: "No instance selected"
                body: "Select one in the run order to see and edit its XML."
            }
            ColumnLayout {
                id: editorColumn
                anchors.fill: parent
                spacing: Theme.s2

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
