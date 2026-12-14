import QtQuick 2.15
import BenchKit.Theme 1.0

TopBarForm {
    // the profile buttons show only their icons when the bar can't fit their words (a narrow window, a big zoom)
    readonly property bool compact: width < Theme.px(830) + 60 + (app.showRecover ? Theme.px(100) : 0)
                                    + (app.sessionOpen ? Theme.px(150) : 0) + (app.showDisconnect ? Theme.px(140) : 0)

    positionChip.text: app.benchText
    statePill.text: app.stateText
    statePill.level: app.stateLevel
    sessionButton.text: app.sessionOpen ? "Close session" : "Open session"
    sessionButton.enabled: app.sessionOpen ? app.canCloseSession : app.canOpenSession
    sessionButton.tip: app.sessionOpen
                       ? (app.canCloseSession ? "Closes the session on " + app.benchText + ": cleanup releases only what it set up"
                                              : app.closeSessionWhy)
                       : (app.canOpenSession ? "Sets up " + app.benchText + " with the Setup configuration"
                                             : app.openSessionWhy)
    sessionButton.onClicked: app.sessionOpen ? app.closeSession() : app.openSession()
    recoverButton.visible: app.showRecover
    recoverButton.enabled: app.canRecover
    recoverButton.busy: app.stateText === "Recovering"
    recoverButton.tip: app.canRecover ? "Clears the fault so a new session can open. Asks first: the bench state is unknown" : app.recoverWhy
    recoverButton.onClicked: app.recover()
    sibenchButton.visible: app.sessionOpen
    sibenchButton.enabled: app.canOpenSibench
    sibenchButton.iconOnly: compact
    sibenchButton.tip: app.canOpenSibench ? "Starts SiBench on " + app.benchText + " as a separate program"
                                          : app.openSibenchWhy
    sibenchButton.onClicked: app.openSibench()
    disconnectButton.visible: app.showDisconnect
    disconnectButton.enabled: app.canDisconnect
    disconnectButton.iconOnly: compact
    disconnectButton.tip: app.canDisconnect ? "Closes the DUT connection on " + app.benchText + ". Asks first, and why"
                                            : app.disconnectWhy
    disconnectButton.onClicked: app.disconnectDut()
    saveProfileButton.onClicked: app.setup.openProfiles("save")
    saveProfileButton.iconOnly: compact
    loadProfileButton.onClicked: app.setup.openProfiles("load")
    loadProfileButton.iconOnly: compact
    themeButton.iconName: app.darkMode ? "sun" : "moon"
    themeButton.iconSize: 16
    themeButton.iconColor: app.darkMode ? Theme.sunIcon : Theme.moonIcon
    themeButton.iconHoverColor: themeButton.iconColor
    themeButton.onClicked: app.toggleDarkMode()
}
