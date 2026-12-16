import QtQuick 2.15

ToolbarForm {
    signal newRequested()
    signal openRequested()
    signal importRequested()
    signal exportRequested()
    signal xmlRequested()
    signal dryRunRequested()
    signal saveRequested()
    signal validationRequested()
    signal themeRequested()

    newButton.onClicked: newRequested()
    openButton.onClicked: openRequested()
    importButton.onClicked: importRequested()
    exportButton.onClicked: exportRequested()
    xmlButton.onClicked: xmlRequested()
    dryRunButton.onClicked: dryRunRequested()
    saveButton.onClicked: saveRequested()
    statusArea.onClicked: validationRequested()
    themeButton.onClicked: themeRequested()
}
