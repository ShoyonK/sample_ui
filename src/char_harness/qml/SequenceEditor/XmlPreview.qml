import QtQuick 2.15
import QtQuick.Controls 2.15

Popup {
    id: dlg
    property alias xml: form.xml
    signal copied()

    modal: true
    anchors.centerIn: Overlay.overlay
    padding: 0
    background: Item {}

    contentItem: XmlPreviewForm {
        id: form
        closeButton.onClicked: dlg.close()
        copyButton.onClicked: {
            form.xmlText.selectAll()
            form.xmlText.copy()
            form.xmlText.deselect()
            dlg.copied()
        }
    }
}
