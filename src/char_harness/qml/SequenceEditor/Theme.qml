pragma Singleton
import QtQuick 2.15
import BenchKit.Theme 1.0 as Kit

// The editor's theme tokens, taken from the shared BenchKit theme (the one SiBench and the Debug Harness use).
// The names are the editor's own, so its screens are unchanged; the values are the kit's.
QtObject {
    readonly property color window: Kit.Theme.canvas
    readonly property color toolbar: Kit.Theme.surface
    readonly property color surface: Kit.Theme.surface
    readonly property color panel: Kit.Theme.surface2
    readonly property color headerRow: Kit.Theme.surface2
    readonly property color border: Kit.Theme.border
    readonly property color borderStrong: Kit.Theme.borderStrong
    readonly property color divider: Kit.Theme.border
    readonly property color text: Kit.Theme.textPrimary
    readonly property color textSecondary: Kit.Theme.textMuted
    readonly property color textMuted: Kit.Theme.textMuted
    readonly property color textFaint: Kit.Theme.borderStrong
    readonly property color textOnDark: Kit.Theme.accentText    // text on `text`-coloured backgrounds (toast)

    readonly property color selectBg: Kit.Theme.infoBg
    readonly property color selectBorder: Kit.Theme.infoFg
    readonly property color accentBg: Kit.Theme.infoBg
    readonly property color accentBorder: Kit.Theme.infoFg
    readonly property color accentText: Kit.Theme.infoFg
    readonly property color condBg: Kit.Theme.okBg
    readonly property color condText: Kit.Theme.okFg
    readonly property color splitBg: Kit.Theme.splitBg
    readonly property color splitBorder: Kit.Theme.splitFg
    readonly property color splitText: Kit.Theme.splitFg
    readonly property color warnBg: Kit.Theme.warnBg
    readonly property color warnBorder: Kit.Theme.warnFg
    readonly property color warnText: Kit.Theme.warnFg
    readonly property color okBg: Kit.Theme.okBg
    readonly property color okText: Kit.Theme.okFg
    readonly property color errBg: Kit.Theme.dangerBg
    readonly property color errText: Kit.Theme.dangerFg
    readonly property color customDot: Kit.Theme.splitFg   // cell has its own settings

    readonly property string ui: Kit.Theme.fontUi
    readonly property string mono: Kit.Theme.fontMono
    readonly property int radius: Kit.Theme.radius
    readonly property int radiusSmall: Kit.Theme.radiusSm

    // ---- text size: the kit's (Windows' display scaling does the rest)
    readonly property real fontScale: Kit.Theme.fontScale
    readonly property int fontTiny: Math.round(10 * fontScale)     // header sub-labels, step numbers
    readonly property int fontSmall: Math.round(11 * fontScale)    // captions, hints, tags, legend
    readonly property int fontBody: Math.round(12 * fontScale)     // most text and controls
    readonly property int fontEmph: Math.round(13 * fontScale)     // card titles
    readonly property int fontTitle: Math.round(14 * fontScale)    // popup titles
    readonly property int fontHeading: Math.round(15 * fontScale)  // sequence name, dialog titles
    readonly property int fontMetric: Math.round(22 * fontScale)   // run-plan numbers

    // ---- sizes that follow the text so nothing clips at larger scales
    readonly property int controlHeight: Math.round(32 * fontScale)
    readonly property int smallControlHeight: Math.round(24 * fontScale)
    readonly property int pillHeight: Math.round(22 * fontScale)
    readonly property int rowHeight: Math.round(40 * fontScale)

    // ---- coverage grid column widths
    readonly property int nameCol: Math.round(300 * fontScale)   // fits an instance name on one line
    readonly property int tagCol: Math.round(70 * fontScale)
    readonly property int condCol: Math.round(104 * fontScale)
    readonly property int splitsCol: Math.round(160 * fontScale)
    readonly property int removeCol: 28

    // ---- pane limits: below these a pane scrolls instead of squeezing its content.
    // Fixed: zoom changes the text, not the window's layout (as in the other tools).
    readonly property int leftPaneMin: 300
    readonly property int leftContentMin: 360  // narrower → left pane scrolls sideways
    readonly property int rightPaneMin: 480
    readonly property int windowMinWidth: leftPaneMin + rightPaneMin + 6
    readonly property int windowMinHeight: 600
}
