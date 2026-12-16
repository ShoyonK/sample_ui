import QtQuick 2.15
import SequenceEditor 1.0

// A test instance name (T.<class>.<nn>.<DUT>.0001.0000.0000.0000), whole and readable: the class stands out,
// the trailing version numbers are muted, and if it must wrap it breaks before them, never inside a segment.
// Names are never elided. One implementation for every place that shows an instance name.
Text {
    id: root
    property string name: "T.RxLpwAdcSnrTest.01.LPW.0001.0000.0000.0000"
    property bool selected: false

    readonly property color baseColor: selected ? Theme.accentText : Theme.text

    function esc(s) { return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;") }
    // a zero-width space after each dot lets the text wrap at segment boundaries only
    function joined(parts) { return parts.map(esc).join(".\u200b") }

    text: {
        var parts = root.name.split(".")
        if (parts.length < 3 || parts[0] !== "T")
            return esc(root.name)
        var muted = Theme.textMuted
        var head = "<font color='" + muted + "'>T.\u200b</font><b>" + esc(parts[1]) + "</b>"
        var main = parts.slice(2, 4)
        var rest = parts.slice(4)
        return head + (main.length ? ".\u200b" + joined(main) : "")
               // the version tail stays together: a wrap goes before it, never inside it
               + (rest.length ? "\u200b<font color='" + muted + "'>." + rest.map(esc).join(".") + "</font>" : "")
    }
    textFormat: Text.StyledText
    wrapMode: Text.Wrap
    font.family: Theme.ui
    font.pixelSize: Theme.fontBody
    color: baseColor
}
