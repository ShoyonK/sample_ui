import QtQuick 2.15
import BenchKit.Theme 1.0

TopBarForm {
    positionChip.text: app.positionText
    statePill.text: app.stateText
    statePill.level: app.stateLevel
    sessionButton.text: app.sessionOpen ? "Close session" : "Open session"
    sessionButton.enabled: app.sessionOpen ? app.canCloseSession : app.canOpenSession
    sessionButton.tip: app.sessionOpen
                       ? (app.canCloseSession ? "Closes the session: cleanup releases only what it set up"
                                              : app.closeSessionWhy)
                       : (app.canOpenSession ? "Sets up the station with the Setup configuration"
                                             : app.openSessionWhy)
    sessionButton.onClicked: app.sessionOpen ? app.closeSession() : app.openSession()
    recoverButton.visible: app.showRecover
    recoverButton.enabled: app.canRecover
    recoverButton.busy: app.stateText === "Recovering"
    recoverButton.tip: app.canRecover ? "Clears the fault so a new session can open. Asks first: the bench state is unknown" : app.recoverWhy
    recoverButton.onClicked: app.recover()
    saveProfileButton.onClicked: app.setup.openProfiles("save")
    loadProfileButton.onClicked: app.setup.openProfiles("load")
    themeButton.iconName: app.darkMode ? "sun" : "moon"
    themeButton.iconSize: 16
    themeButton.iconColor: app.darkMode ? Theme.sunIcon : Theme.moonIcon
    themeButton.iconHoverColor: themeButton.iconColor
    themeButton.onClicked: app.toggleDarkMode()
}
