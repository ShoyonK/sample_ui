import QtQuick 2.15

DefaultsPanelForm {
    // Emitted by each DefaultField delegate (they call panel.defaultEdited).
    signal defaultEdited(string key, string text)
    signal releaseDirEdited(string text)
    signal releaseDirBrowseRequested()

    releaseField.onEditingFinished: releaseDirEdited(releaseField.text)
    browseReleaseButton.onClicked: releaseDirBrowseRequested()
}
