import QtQuick 2.15
import BenchKit.Theme 1.0
import "../dialogs"

TopBarForm {
    id: bar
    readonly property var appState: app.state

    chipChip.text: appState.chipLabel
    positionControl.currentIndex: appState.position - 1
    positionControl.onActivated: appState.setPosition(index + 1)
    connectionPill.text: appState.connectionText
    connectionPill.level: appState.connectionLevel
    recoverButton.visible: app.faultRecovery.hasFault
    recoverButton.busy: app.faultRecovery.busy
    recoverButton.tip: app.faultRecovery.faultText + ". Applies the safe state and clears the fault."
    recoverButton.onClicked: app.faultRecovery.recover()
    phyChip.text: appState.phyText
    themeButton.iconName: appState.darkMode ? "sun" : "moon"
    themeButton.iconSize: 16
    themeButton.iconColor: appState.darkMode ? Theme.sunIcon : Theme.moonIcon
    themeButton.iconHoverColor: themeButton.iconColor
    themeButton.onClicked: appState.toggleDarkMode()
    // the pill opens the connection drop-down under it, and closes it again
    connectionPill.checked: app.connection.sheetOpen
    connectionPill.onClicked: app.connection.sheetOpen ? app.connection.closeSheet() : app.connection.openSheet()
    searchButton.onClicked: app.palette.open()

    ConnectSheet { anchorItem: bar.connectionPill }
}
