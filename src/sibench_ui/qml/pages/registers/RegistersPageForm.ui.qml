import QtQuick 2.15
import QtQuick.Controls 2.15
import BenchKit.Theme 1.0

SplitView {
    id: root
    width: 1500
    height: 760
    orientation: Qt.Horizontal

    property alias tree: tree
    property alias favorites: favorites
    property alias detail: detail

    handle: Item {
        implicitWidth: 10
    }

    PeripheralTree {
        id: tree
        // grows with zoom so names stay readable, but at most 28% of the page so the register detail keeps its
        // minimum width (560) down to the 1180 px window
        SplitView.preferredWidth: Math.max(260, Math.min(Math.max(360, Theme.px(360)), root.width * 0.28))
        SplitView.minimumWidth: 260
    }

    FavoritesPanel {
        id: favorites
        SplitView.preferredWidth: Math.max(150, Math.min(Math.max(190, Theme.px(190)), root.width * 0.15))
        SplitView.minimumWidth: 150
    }

    RegisterDetail {
        id: detail
        SplitView.fillWidth: true
        SplitView.minimumWidth: 560
    }
}
