import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0

ScrollBar {
    id: bar
    policy: ScrollBar.AsNeeded
    // hidden while everything fits: with its own handle, Qt 5.15 drew a bar the full height of a list that
    // didn't scroll. Set policy to choose when it shows, not visible: that would replace this binding
    visible: policy === ScrollBar.AlwaysOn || (policy === ScrollBar.AsNeeded && size < 1.0)
    contentItem: Rectangle {
        implicitWidth: 6
        implicitHeight: 6
        radius: 3
        color: Theme.borderStrong
        opacity: bar.active ? 1 : 0.6
    }
}
