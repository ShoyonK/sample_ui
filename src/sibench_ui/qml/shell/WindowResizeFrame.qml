import QtQuick 2.15
import QtQuick.Window 2.15
import BenchKit.Theme 1.0

// The edges of a frameless window: a thin border, and handles along each side and corner that let Windows
// resize it. Neither shows while the window is maximised.
Item {
    id: frame
    readonly property var hostWindow: Window.window
    readonly property bool active: hostWindow !== null && hostWindow.visibility === Window.Windowed
    readonly property int grip: 6       // how far in from the edge a press resizes
    readonly property int corner: 12    // corners take a larger square, easier to hit

    Rectangle {
        anchors.fill: parent
        visible: frame.active
        color: "transparent"
        border.color: Theme.borderStrong
        border.width: 1
    }

    // edges: the Qt.Edges to resize, and where each handle sits
    readonly property var handles: [
        { edges: Qt.LeftEdge,                 cursor: Qt.SizeHorCursor,   x: 0, y: 1, w: 0, h: 2 },
        { edges: Qt.RightEdge,                cursor: Qt.SizeHorCursor,   x: 2, y: 1, w: 0, h: 2 },
        { edges: Qt.TopEdge,                  cursor: Qt.SizeVerCursor,   x: 1, y: 0, w: 2, h: 0 },
        { edges: Qt.BottomEdge,               cursor: Qt.SizeVerCursor,   x: 1, y: 2, w: 2, h: 0 },
        { edges: Qt.TopEdge | Qt.LeftEdge,     cursor: Qt.SizeFDiagCursor, x: 0, y: 0, w: 1, h: 1 },
        { edges: Qt.BottomEdge | Qt.RightEdge, cursor: Qt.SizeFDiagCursor, x: 2, y: 2, w: 1, h: 1 },
        { edges: Qt.TopEdge | Qt.RightEdge,    cursor: Qt.SizeBDiagCursor, x: 2, y: 0, w: 1, h: 1 },
        { edges: Qt.BottomEdge | Qt.LeftEdge,  cursor: Qt.SizeBDiagCursor, x: 0, y: 2, w: 1, h: 1 }
    ]

    Repeater {
        model: frame.active ? frame.handles : []
        delegate: MouseArea {
            // x/y: 0 start, 1 between the corners, 2 end; w/h: 0 a grip thick, 1 a corner, 2 the span between
            readonly property var spec: modelData
            x: spec.x === 0 ? 0 : spec.x === 1 ? frame.corner : frame.width - width
            y: spec.y === 0 ? 0 : spec.y === 1 ? frame.corner : frame.height - height
            width: spec.w === 0 ? frame.grip : spec.w === 1 ? frame.corner : frame.width - 2 * frame.corner
            height: spec.h === 0 ? frame.grip : spec.h === 1 ? frame.corner : frame.height - 2 * frame.corner
            // the corners only answer within a grip of the edges, so the square doesn't eat clicks inside
            readonly property bool isCorner: spec.w === 1
            cursorShape: spec.cursor
            hoverEnabled: false
            onPressed: {
                if (isCorner) {
                    const nearX = spec.x === 0 ? mouse.x < frame.grip : mouse.x >= width - frame.grip
                    const nearY = spec.y === 0 ? mouse.y < frame.grip : mouse.y >= height - frame.grip
                    if (!nearX && !nearY) {
                        mouse.accepted = false
                        return
                    }
                }
                frame.hostWindow.startSystemResize(spec.edges)
            }
        }
    }
}
