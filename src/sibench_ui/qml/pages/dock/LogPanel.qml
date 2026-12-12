import QtQuick 2.15

LogPanelForm {
    id: panel
    readonly property var vm: app.log
    property bool inWindow: false

    levelControl.model: vm.levelLabels
    levelControl.checkedStates: vm.levelStates
    levelControl.onActivated: vm.toggleLevel(index)
    // Bound both ways: the dock and the popped-out log are two panels on one view model, so a search typed in
    // one shows in the other (it showed an empty box while the list was still filtered).
    searchField.text: vm.searchText
    searchField.onTextEdited: vm.setSearchText(searchField.text)
    searchField.onAccepted: vm.nextMatch()
    matchLabel.text: vm.matchText
    // the match arrows only while searching, which leaves the search field room in a narrow dock
    previousButton.visible: vm.searchText !== ""
    nextButton.visible: previousButton.visible
    previousButton.enabled: vm.hasMatches
    previousButton.onClicked: vm.previousMatch()
    nextButton.enabled: previousButton.enabled
    nextButton.onClicked: vm.nextMatch()
    saveButton.onClicked: vm.saveLog()
    clearButton.onClicked: vm.clear()
    popOutButton.visible: !inWindow
    popOutButton.onClicked: vm.setPoppedOut(true)
    hideButton.visible: !inWindow
    hideButton.onClicked: app.dock.toggle()
    hideButton.tip: "Hide panels · " + app.palette.shortcutMap["toggle_dock"]
    list.model: vm.model
    // Follow new lines unless the user is searching or has scrolled up to read.
    property bool following: true
    list.onMovementEnded: following = list.atYEnd   // dragged, flicked or wheeled
    // after the new rows are laid out (at once, the view stopped a line short), and once for a burst of lines
    function followEnd() {
        if (vm.searchText === "" && following)   // again: a scroll or a search may have come since
            list.positionViewAtEnd()
    }
    list.onCountChanged: if (vm.searchText === "" && following) Qt.callLater(followEnd)
    Connections {
        target: panel.scrollBar                         // or dragged the scroll bar
        function onPressedChanged() {
            if (!target.pressed)
                panel.following = panel.list.atYEnd
        }
    }

    Connections {
        target: panel.vm
        function onCurrentMatchMoved(row) {
            panel.list.positionViewAtIndex(row, ListView.Center)
        }
    }
}
