import QtQuick 2.15

CoveragePanelForm {
    // Emitted by delegates (CoverageCell, SplitChip, CoverageRow call panel.xxx).
    signal cellToggled(string test, string cond)
    signal cellSelected(string test, string cond, string mode)
    signal splitToggled(string test, string letter)
    signal removeTestRequested(string test)
    signal addTestRequested()
    signal tagSelected(string tag)
    signal searchEdited(string text)

    addTestButton.onClicked: addTestRequested()
    tagCombo.onActivated: tagSelected(tagCombo.currentText)
    searchField.onTextChanged: searchEdited(searchField.text)
    clearSearchArea.onClicked: { searchField.text = ""; searchField.forceActiveFocus() }
}
