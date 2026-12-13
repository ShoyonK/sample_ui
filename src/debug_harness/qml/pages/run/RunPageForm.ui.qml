import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// The Run page (H-RUN-5..10). Before a run: the plan, what it will do and its problems, with Start and Discard.
// Then: what's running at which condition, its set-up and cleanup, each step's status with the failure of a
// failed one, and Cancel.
Item {
    id: root

    property alias emptyState: emptyState
    property alias content: content
    property alias titleLabel: titleLabel
    property alias outcomePill: outcomePill
    property alias conditionLabel: conditionLabel
    property alias summaryLabel: summaryLabel
    property alias logLabel: logLabel
    property alias abortButton: abortButton
    property alias startButton: startButton
    property alias copyOutcomeButton: copyOutcomeButton
    property alias copyProblemsButton: copyProblemsButton
    property alias discardButton: discardButton
    property alias startWhyLabel: startWhyLabel
    property alias stepsView: stepsView
    property alias phasesView: phasesView
    property alias sideTitle: sideTitle
    property alias planColumn: planColumn
    property alias factsRepeater: factsRepeater
    property alias issuesView: issuesView
    property alias issuesTitle: issuesTitle
    property real sideWidth: Math.max(300, Theme.px(320))

    EmptyState {
        id: emptyState
        anchors.centerIn: parent
        iconName: "play"
        title: "Nothing has run yet"
        body: "Open a session from the top bar, then run an instance from Tests."
    }

    ColumnLayout {
        id: content
        anchors.fill: parent
        anchors.margins: Theme.s4
        spacing: Theme.s3

        Card {
            Layout.fillWidth: true
            implicitHeight: headerColumn.implicitHeight + 2 * Theme.s4

            ColumnLayout {
                id: headerColumn
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: Theme.s4
                spacing: Theme.s2

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.s3
                    Text {
                        id: titleLabel
                        objectName: "runTitle"
                        text: "Run of RxLpwAgcSweepTest"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontTitle
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    StatusPill {
                        id: outcomePill
                        objectName: "runOutcome"
                        text: "Finished with failures"
                        level: "danger"
                    }
                    IconButton {
                        id: copyOutcomeButton
                        objectName: "copyOutcomeButton"
                        iconName: "copy"
                        tip: "Copy the error"
                    }
                    Item {
                        Layout.fillWidth: true
                    }
                    AppButton {
                        id: discardButton
                        objectName: "discardButton"
                        text: "Discard"
                        iconName: "close"
                    }
                    AppButton {
                        id: startButton
                        objectName: "startButton"
                        text: "Start"
                        iconName: "play"
                        variant: "run"
                    }
                    AppButton {
                        id: abortButton
                        objectName: "abortButton"
                        text: "Cancel run"
                        iconName: "stop"
                        variant: "danger"
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.s4
                    Text {
                        id: conditionLabel
                        objectName: "runCondition"
                        text: "25 °C, simulated chamber"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontSm
                        color: Theme.textMuted
                    }
                    Text {
                        id: summaryLabel
                        objectName: "runSummary"
                        text: "2 passed · 1 failed · 1 cancelled"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontSm
                        color: Theme.textMuted
                    }
                    Item {
                        Layout.fillWidth: true
                    }
                    Text {
                        id: startWhyLabel
                        objectName: "startWhy"
                        text: "Open a session first"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontSm
                        color: Theme.textMuted
                    }
                    Text {
                        id: logLabel
                        objectName: "runLog"
                        text: "C:\\bench\\runs\\act-7.log"
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fontXs
                        color: Theme.textMuted
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Theme.s3

            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: Theme.s3
                    spacing: Theme.s2
                    RowLayout {
                        id: issuesTitle
                        Layout.fillWidth: true
                        Text {
                            Layout.fillWidth: true
                            text: "Problems"
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fontHeading
                            font.weight: Font.DemiBold
                            color: Theme.textPrimary
                        }
                        IconButton {
                            id: copyProblemsButton
                            objectName: "copyProblemsButton"
                            iconName: "copy"
                            tip: "Copy the problems"
                        }
                    }
                    ListView {
                        id: issuesView
                        objectName: "planIssues"
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.min(contentHeight, Theme.px(160))
                        clip: true
                        spacing: Theme.s1
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: AppScrollBar { }
                        delegate: PlanIssue {
                            width: issuesView.width
                        }
                    }
                    Text {
                        text: "Steps"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontHeading
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    ListView {
                        id: stepsView
                        objectName: "stepsView"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 2
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: AppScrollBar { }
                        delegate: StepRow {
                            width: stepsView.width
                        }
                    }
                }
            }

            Card {
                Layout.fillHeight: true
                Layout.preferredWidth: root.sideWidth

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: Theme.s3
                    spacing: Theme.s2
                    Text {
                        id: sideTitle
                        text: "Set-up and cleanup"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontHeading
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    Flickable {
                        id: planColumn
                        objectName: "planFacts"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        contentHeight: factsColumn.height
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: AppScrollBar { }

                        ColumnLayout {
                            id: factsColumn
                            width: planColumn.width
                            spacing: Theme.s2
                            Repeater {
                                id: factsRepeater
                                model: 0
                                delegate: PlanFact {
                                    Layout.fillWidth: true
                                }
                            }
                        }
                    }
                    ListView {
                        id: phasesView
                        objectName: "phasesView"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 4
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: AppScrollBar { }
                        delegate: Text {
                            width: phasesView.width
                            text: model.message
                            wrapMode: Text.WordWrap
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fontSm
                            color: model.kind === "cleanup" ? Theme.textMuted : Theme.textPrimary
                        }
                    }
                }
            }
        }
    }
}
