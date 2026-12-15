import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// The plan the station resolved, shown over the page the run was asked from (H-RUN-5): what it will do, its
// problems and its steps, with Start and Discard.
ColumnLayout {
    id: root
    width: 640
    spacing: 12

    property alias titleLabel: titleLabel
    property alias factsRepeater: factsRepeater
    property alias issuesTitle: issuesTitle
    property alias copyProblemsButton: copyProblemsButton
    property alias issuesView: issuesView
    property alias stepsTitle: stepsTitle
    property alias stepsView: stepsView
    property alias startWhyLabel: startWhyLabel
    property alias discardButton: discardButton
    property alias startButton: startButton
    property real listMax: 200

    Text {
        id: titleLabel
        objectName: "planTitle"
        Layout.fillWidth: true
        Layout.topMargin: 20
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        text: "Run of Debug_Sequence"
        wrapMode: Text.Wrap     // it can name an instance: never cut short
        font.family: Theme.fontUi
        font.pixelSize: Theme.fontLg
        font.weight: Font.DemiBold
        color: Theme.textPrimary
    }
    ColumnLayout {
        objectName: "planFacts"
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        spacing: Theme.s1
        Repeater {
            id: factsRepeater
            model: 0
            delegate: PlanFact {
                Layout.fillWidth: true
            }
        }
    }
    RowLayout {
        id: issuesTitle
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        Text {
            Layout.fillWidth: true
            text: "Problems"
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontSm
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
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        Layout.preferredHeight: Math.min(contentHeight, root.listMax * 0.6)
        clip: true
        spacing: Theme.s1
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: AppScrollBar { }
        delegate: PlanIssue {
            width: issuesView.width
        }
    }
    Text {
        id: stepsTitle
        Layout.leftMargin: 20
        text: "Steps"
        font.family: Theme.fontUi
        font.pixelSize: Theme.fontSm
        font.weight: Font.DemiBold
        color: Theme.textPrimary
    }
    ListView {
        id: stepsView
        objectName: "stepsView"
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        Layout.preferredHeight: Math.min(contentHeight, root.listMax)
        clip: true
        spacing: 2
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: AppScrollBar { }
        delegate: StepRow {
            width: stepsView.width
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        Layout.bottomMargin: 18
        spacing: Theme.s2

        Text {
            id: startWhyLabel
            objectName: "startWhy"
            Layout.fillWidth: true
            text: "Open a session first"
            wrapMode: Text.WordWrap
            font.family: Theme.fontUi
            font.pixelSize: Theme.fontSm
            color: Theme.textMuted
        }
        AppButton {
            id: discardButton
            objectName: "discardButton"
            text: "Discard"
        }
        AppButton {
            id: startButton
            objectName: "startButton"
            text: "Start"
            iconName: "play"
            variant: "run"
        }
    }
}
