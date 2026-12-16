import QtQuick 2.15
import QtQuick.Layouts 1.15
import SequenceEditor 1.0

Card {
    id: root
    width: 540
    title: "Rules"

    property var rules: DesignData.rules
    property alias addButton: addButton

    actions: [
        Btn { id: addButton; text: "+ Add rule"; small: true }
    ]

    Repeater {
        model: root.rules
        RuleRow {
            Layout.fillWidth: true
            panel: root
            ruleIndex: modelData.index
            match: modelData.match
            conds: modelData.conds
            splits: modelData.splits
        }
    }

    Text {
        visible: root.rules.length === 0
        text: "No rules yet. Add one to assign tests to conditions."
        font.pixelSize: Theme.fontBody
        color: Theme.textMuted
    }
}
