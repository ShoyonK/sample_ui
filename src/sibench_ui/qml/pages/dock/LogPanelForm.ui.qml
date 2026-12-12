import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0
import SiBench.Widgets 1.0

// Req 35 log view: level checkboxes, search with next/previous, save, clear, pop-out.
Card {
    id: root
    width: 500
    height: 230

    property alias scrollBar: logScrollBar
    property alias header: header
    property alias levelControl: levelControl
    property alias searchField: searchField
    property alias matchLabel: matchLabel
    property alias previousButton: previousButton
    property alias nextButton: nextButton
    property alias saveButton: saveButton
    property alias clearButton: clearButton
    property alias popOutButton: popOutButton
    property alias hideButton: hideButton
    property alias list: list

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        CardHeader {
            id: header
            title: "Log"
            Layout.fillWidth: true
            IconButton { id: saveButton; objectName: "logSaveButton"; iconName: "save"; tip: "Save log…" }
            IconButton { id: clearButton; objectName: "logClearButton"; iconName: "erase"; tip: "Clear log" }
            IconButton { id: popOutButton; objectName: "logPopOutButton"; iconName: "export"; tip: "Open in its own window" }
            IconButton { id: hideButton; objectName: "dockHideButton"; iconName: "down"; tip: "Hide panels" }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: Theme.s2
            Layout.rightMargin: Theme.s2
            Layout.topMargin: 6
            spacing: 6
            SegmentedControl {
                id: levelControl
                objectName: "logLevels"
                model: ["Debug", "Info", "Warning", "Error"]
                multi: true
                small: true
                checkedStates: [true, true, true, true]
            }
            AppTextField {
                id: searchField
                objectName: "logSearchField"
                leadingIcon: "search"
                implicitHeight: Math.max(24, Theme.px(24))
                placeholderText: "Search"
                Layout.fillWidth: true
                Layout.minimumWidth: Math.max(80, Theme.px(84))   // room for the icon and "Search"
            }
            Text {
                id: matchLabel
                text: ""
                visible: text !== ""
                font.pixelSize: Theme.fontXs
                color: Theme.textMuted
            }
            IconButton { id: previousButton; objectName: "logPreviousMatch"; iconName: "up"; tip: "Previous match"; implicitWidth: Math.max(22, Theme.px(22)); implicitHeight: Math.max(22, Theme.px(22)) }
            IconButton { id: nextButton; objectName: "logNextMatch"; iconName: "down"; tip: "Next match"; implicitWidth: Math.max(22, Theme.px(22)); implicitHeight: Math.max(22, Theme.px(22)) }
        }

        ListView {
            id: list
            objectName: "logList"
            clip: true
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: Theme.s2
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: AppScrollBar { id: logScrollBar }
            delegate: Rectangle {
                width: ListView.view ? ListView.view.width : 400
                height: line.implicitHeight + 2
                color: model.current ? SiTheme.changed : model.match ? SiTheme.noteBg : "transparent"
                Text {
                    id: line
                    width: Math.max(0, parent.width - 10)
                    text: model.text
                    font.family: Theme.fontMono
                    font.pixelSize: Theme.fontXs
                    color: Theme.logColor(model.level)
                    wrapMode: Text.Wrap
                }
            }
        }
    }
}
