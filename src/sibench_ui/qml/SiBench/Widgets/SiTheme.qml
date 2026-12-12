pragma Singleton
import QtQuick 2.15
import BenchKit.Theme 1.0

// SiBench's own tokens, on top of the shared Theme: registers, bits, notes and the colors of operation kinds.
// They mean something only in SiBench, so they live here rather than in the kit.
QtObject {
    readonly property bool dark: Theme.dark

    readonly property color changed:  dark ? "#3D3814" : "#FFF6BF"   // changed-field highlight (req 5)
    readonly property color noteBg:   dark ? "#2E2A16" : "#FFFBEA"   // field has a note (req 10)

    // bit grid: set bits are a soft red tint with deep red digits, so the pattern reads without glare
    readonly property color bitOn:       dark ? "#4A2626" : "#FFD8D8"
    readonly property color bitOnBorder: dark ? "#7A3A3A" : "#F4A3A3"
    readonly property color bitOnText:   dark ? "#FFB4B4" : "#B42525"
    readonly property color bitHover:    dark ? "#2C1E1E" : "#FFF3F3"

    // access type -> tone (req 7 semantics)
    function accessTone(key) {
        return ({ ro: "info", rw: "ok", wo: "danger", w1: "warn", rw1: "split" })[key] || "mute"
    }
    // operation kind -> tone
    function kindTone(kind) {
        return ({ register_write: "ok", field_write: "ok", rf_switch: "split", load_phy: "info",
                  signal_generator: "warn", gfsk_packet: "warn" })[kind] || "mute"
    }
    // action/operation type colors (req 13: "Items colored by type")
    readonly property var kindColorsLight: ({ custom_function: "#E8590C", rf_switch: "#7950F2",
        signal_generator: "#0C8599", gfsk_packet: "#0C8599", load_phy: "#1C7ED6", load_wifi_phy: "#1098AD",
        dut_control_method: "#C2255C", dut_reconnect: "#2B8A3E", sequence: "#862E9C", prs_route: "#5F3DC4" })
    readonly property var kindColorsDark: ({ custom_function: "#FF922B", rf_switch: "#9775FA",
        signal_generator: "#3BC9DB", gfsk_packet: "#3BC9DB", load_phy: "#4DABF7", load_wifi_phy: "#66D9E8",
        dut_control_method: "#F06595", dut_reconnect: "#69DB7C", sequence: "#DA77F2", prs_route: "#B197FC" })
    function kindColor(kind) {
        return (dark ? kindColorsDark : kindColorsLight)[kind] || Theme.textMuted
    }
}
