pragma Singleton
import QtQuick 2.15

// Design tokens. Every color, size and font in the app comes from here, so dark mode is one flag.
QtObject {
    property bool dark: false

    // surfaces
    readonly property color canvas:       dark ? "#111214" : "#F6F6F4"
    readonly property color surface:      dark ? "#1A1B1E" : "#FFFFFF"
    readonly property color surface2:     dark ? "#1F2023" : "#FAFAF8"
    readonly property color select:       dark ? "#26272B" : "#F0F0EC"
    readonly property color border:       dark ? "#2A2C30" : "#E6E6E3"
    readonly property color borderStrong: dark ? "#3A3C41" : "#D6D6D2"

    // text
    readonly property color textPrimary: dark ? "#ECECEC" : "#1C1C1C"
    // muted text carries data too (addresses, headers), so it keeps 4.5:1: about 5.3:1 on surface in light,
    // 6.2:1 in dark
    readonly property color textMuted:   dark ? "#9A9A9A" : "#6B6B67"

    // primary action
    readonly property color accent:      dark ? "#FFFFFF" : "#111111"
    readonly property color accentHover: dark ? "#DCDCDC" : "#333333"
    readonly property color accentText:    dark ? "#111111" : "#FFFFFF"

    // semantic tints: background / foreground pairs
    readonly property color infoBg:   dark ? "#1C2540" : "#EEF3FF"
    readonly property color infoFg:   dark ? "#8EA6F5" : "#3B5BDB"
    readonly property color okBg:     dark ? "#16301F" : "#EAF7EE"
    readonly property color okFg:     dark ? "#6FCF8A" : "#2B8A3E"
    readonly property color warnBg:   dark ? "#3A2A12" : "#FFF4E5"
    readonly property color warnFg:   dark ? "#F2B262" : "#C76A00"
    readonly property color dangerBg: dark ? "#3A1A1A" : "#FDECEC"
    readonly property color dangerFg: dark ? "#F28B8B" : "#C92A2A"
    readonly property color splitBg:  dark ? "#272040" : "#F1EEFF"
    readonly property color splitFg:  dark ? "#B4A2F5" : "#6741D9"
    readonly property color focusRing: dark ? "#8EA6F5" : "#3B5BDB"   // keyboard focus, same hue as info

    // Run / Start buttons: a solid red that says "this is how you set it going". White text keeps 5:1 or better.
    readonly property color runBg:      dark ? "#C93434" : "#C92A2A"
    readonly property color runBgHover: dark ? "#B02A2A" : "#A82222"
    readonly property color runText:    "#FFFFFF"

    // theme toggle: the sun only shows on the dark surface, the moon only on the light one
    readonly property color sunIcon:  "#FFB020"
    readonly property color moonIcon: "#4C5FD5"

    // checked checkboxes are solid ink, so "checked" never reads as an error or a set bit
    readonly property color checkOn:       textPrimary
    readonly property color checkOnBorder: textPrimary
    readonly property color checkMark:     surface
    readonly property color checkHover:    dark ? "#2C1E1E" : "#FFF3F3"

    // the dark consoles (run output, Python output, connect log) stay dark in both themes
    readonly property color consoleBg:        "#141414"
    readonly property color consoleText:      "#D8D8D8"
    readonly property color consoleTitle:     "#9A9A9A"
    readonly property color consoleButton:    "#BDBDBD"
    readonly property color consoleHover:     "#2A2A2A"
    readonly property color consoleTime:      "#7A7A7A"
    readonly property color consoleOk:        "#7EE29A"
    readonly property color consoleError:     "#FF8A8A"
    readonly property color consoleWarn:      "#FFC66B"
    readonly property color consoleInfo:      "#8EC7FF"
    readonly property color consoleInput:     "#E8D37A"
    readonly property color consoleNote:      "#8A8A8A"
    readonly property color consoleSelection: "#3B5BDB"
    readonly property color selectedText:     "#FFFFFF"   // text inside a selection, on infoFg/consoleSelection
    readonly property color overlay:     dark ? "#99000000" : "#59111111"

    // spacing, shape, type
    readonly property int s1: 4
    readonly property int s2: 8
    readonly property int s3: 12
    readonly property int s4: 16
    readonly property int s6: 24
    readonly property int radius: 8
    readonly property int radiusSm: 6
    readonly property int rowHeight: Math.max(28, px(28))
    readonly property int headerHeight: Math.max(44, px(44))

    readonly property string fontUi: "Segoe UI"
    readonly property string fontMono: "Consolas"
    readonly property string fontIcons: "Segoe MDL2 Assets"

    // One knob for every text and icon size in the app. Bound to Preferences.font_scale in Main.qml
    // (1.0 = 100%, 0.7..1.5 in 10% steps).
    property real fontScale: 1.0
    function px(size) { return Math.max(7, Math.round(size * fontScale)) }

    readonly property int fontTiny: px(10)      // bit numbers
    readonly property int fontXs: px(11)        // helper text, chips, table headers
    readonly property int fontSm: px(12)        // buttons, secondary text
    readonly property int fontMd: px(13)        // body text
    readonly property int fontValue: px(14)     // register value field
    readonly property int fontHeading: px(15)   // dialog titles, app name
    readonly property int fontLg: px(16)        // empty-state titles
    readonly property int fontTitle: px(17)     // register name in the detail header
    readonly property int fontDisplay: px(20)   // chip family ("LION A0"), peripheral title
    readonly property int fontXl: px(22)        // stat tiles

    function toneBg(tone) {
        return ({ info: infoBg, ok: okBg, warn: warnBg, danger: dangerBg, split: splitBg })[tone] || select
    }
    function toneFg(tone) {
        return ({ info: infoFg, ok: okFg, warn: warnFg, danger: dangerFg, split: splitFg })[tone] || textMuted
    }
    // a list row's background: selected, hovered or plain
    function rowColor(selected, hovered) {
        return selected ? select : (hovered ? surface2 : "transparent")
    }
    function logColor(level) {
        return ({ error: dangerFg, warning: warnFg, success: okFg })[level] || textMuted
    }
}
