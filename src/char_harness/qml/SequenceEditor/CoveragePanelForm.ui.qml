import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Components 1.0
import SequenceEditor 1.0

// Coverage grid. The body scrolls both ways; the header row stays pinned
// at the top and follows the body's horizontal scroll.
Card {
    id: root
    width: 980
    height: 420
    title: "Coverage"

    property var tags: DesignData.tags
    property var coverageHeader: DesignData.coverageHeader
    property var coverage: DesignData.coverage
    property string coverageInfo: DesignData.coverageInfo     // "7 tests" or "2 of 7 tests · 3 of 13 conditions"
    property string coverageEmpty: DesignData.coverageEmpty   // why the matrix is empty, or ""

    readonly property int frozenWidth: Theme.removeCol + Theme.nameCol + Theme.tagCol
    // condition columns vary in width (wider when they have many overrides)
    readonly property int gridWidth: frozenWidth + condHeaderRow.implicitWidth + Theme.splitsCol

    property alias addTestButton: addTestButton
    property alias tagCombo: tagCombo
    property alias searchField: searchField
    property alias clearSearchArea: clearSearchArea
    property alias bodyFlick: bodyFlick

    actions: [
        AppComboBox {
            id: tagCombo
            model: root.tags
            implicitHeight: Theme.smallControlHeight
            implicitWidth: Math.round(120 * Theme.fontScale)
            font.pixelSize: Theme.fontSmall
            displayText: "Tag: " + currentText
        },
        Btn { id: addTestButton; text: "+ Add test"; small: true }
    ]

    // ---- search: filters tests (rows) and conditions (columns)
    RowLayout {
        Layout.fillWidth: true
        spacing: 12

        SearchField {
            id: searchField
            Layout.fillWidth: true
            Layout.maximumWidth: 460
            implicitHeight: Theme.smallControlHeight
            leftPadding: 28
            rightPadding: 28
            selectByMouse: true
            font.pixelSize: Theme.fontSmall
            placeholderText: "Search tests, tags, conditions or temps — e.g.  rx  85  -30..0  >50"
            background: Rectangle {
                radius: 6
                color: Theme.surface
                border.color: searchField.activeFocus ? Theme.selectBorder : Theme.border
            }

            Text {
                anchors.left: parent.left
                anchors.leftMargin: 9
                anchors.verticalCenter: parent.verticalCenter
                text: "⌕"
                font.pixelSize: Theme.fontBody
                color: Theme.textMuted
            }
            Text {
                visible: searchField.text !== ""
                anchors.right: parent.right
                anchors.rightMargin: 9
                anchors.verticalCenter: parent.verticalCenter
                text: "✕"
                font.pixelSize: Theme.fontSmall
                color: clearSearchArea.containsMouse ? Theme.text : Theme.textMuted

                MouseArea {
                    id: clearSearchArea
                    anchors.fill: parent
                    anchors.margins: -6
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                }
            }
        }

        Text {
            Layout.fillWidth: true
            text: root.coverageInfo
            elide: Text.ElideLeft
            horizontalAlignment: Text.AlignRight
            font.pixelSize: Theme.fontSmall
            color: searchField.text !== "" ? Theme.accentText : Theme.textMuted
        }
    }

    // ---- pinned header (clipped, shifted by the body's horizontal scroll)
    Item {
        id: headerClip
        Layout.fillWidth: true
        // tall enough for the condition with the most override lines
        implicitHeight: Math.max(Theme.rowHeight, condHeaderRow.implicitHeight)
        clip: true

        Rectangle {
            x: -bodyFlick.contentX
            width: Math.max(headerClip.width, root.gridWidth)
            height: headerClip.height
            color: Theme.headerRow

            Rectangle {
                anchors.bottom: parent.bottom
                width: parent.width
                height: 1
                color: Theme.border
            }

            // frozen Test / Tag header: counter-shifted so it stays at the left edge
            Rectangle {
                x: bodyFlick.contentX
                z: 1
                width: root.frozenWidth
                height: parent.height
                color: Theme.headerRow

                Rectangle {
                    anchors.bottom: parent.bottom
                    width: parent.width
                    height: 1
                    color: Theme.border
                }
                Rectangle {
                    visible: bodyFlick.contentX > 0
                    anchors.right: parent.right
                    width: 1
                    height: parent.height
                    color: Theme.border
                }

                Row {
                    anchors.fill: parent
                    Item { width: Theme.removeCol; height: 1 }
                    Text {
                        width: Theme.nameCol
                        height: parent.height
                        verticalAlignment: Text.AlignVCenter
                        text: "Test"
                        font.pixelSize: Theme.fontBody
                        color: Theme.textSecondary
                    }
                    Text {
                        width: Theme.tagCol
                        height: parent.height
                        verticalAlignment: Text.AlignVCenter
                        text: "Tag"
                        font.pixelSize: Theme.fontBody
                        color: Theme.textSecondary
                    }
                }
            }

            Row {
                anchors.fill: parent

                Item { width: root.frozenWidth; height: 1 }
                Row {
                    id: condHeaderRow
                    Repeater {
                        model: root.coverageHeader
                        CoverageHeaderCellForm {
                            dividerHeight: headerClip.height
                            name: modelData.name
                            label: modelData.label
                            temp: modelData.temp
                            ovr: modelData.ovr
                            gridCols: modelData.gridCols
                            span: modelData.span
                            colSelected: modelData.colSelected
                        }
                    }
                }
                Text {
                    width: Theme.splitsCol
                    height: parent.height
                    verticalAlignment: Text.AlignVCenter
                    horizontalAlignment: Text.AlignHCenter
                    text: "Splits"
                    font.pixelSize: Theme.fontBody
                    color: Theme.textSecondary
                }
            }
        }
    }

    // ---- scrolling body
    Flickable {
        id: bodyFlick
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 80
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        contentWidth: Math.max(width, root.gridWidth)
        contentHeight: bodyCol.implicitHeight

        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
        ScrollBar.horizontal: ScrollBar { policy: ScrollBar.AsNeeded }

        Column {
            id: bodyCol
            width: bodyFlick.contentWidth

            Repeater {
                model: root.coverage
                CoverageRow {
                    width: bodyCol.width
                    frozenX: bodyFlick.contentX
                    panel: root
                    testName: modelData.name
                    tag: modelData.tag
                    cells: modelData.cells
                    splits: modelData.splits
                    rowSelected: modelData.rowSelected
                }
            }

            Text {
                visible: root.coverageEmpty !== ""
                width: bodyFlick.width - 12
                topPadding: 12
                bottomPadding: 6
                leftPadding: 6
                wrapMode: Text.WordWrap
                text: root.coverageEmpty
                font.pixelSize: Theme.fontBody
                color: Theme.textMuted
            }
        }
    }

    // ---- legend
    RowLayout {
        Layout.fillWidth: true
        spacing: 14

        Row {
            spacing: 5
            Rectangle { width: 12; height: 12; radius: 3; color: Theme.accentBg; border.color: Theme.accentBorder; anchors.verticalCenter: parent.verticalCenter }
            Text { text: "from rule"; font.pixelSize: Theme.fontSmall; color: Theme.textMuted }
        }
        Row {
            spacing: 5
            Rectangle { width: 12; height: 12; radius: 3; color: Theme.warnBg; border.color: Theme.warnBorder; anchors.verticalCenter: parent.verticalCenter }
            Text { text: "manual override"; font.pixelSize: Theme.fontSmall; color: Theme.textMuted }
        }
        Row {
            spacing: 5
            Rectangle { width: 12; height: 12; radius: 3; color: Theme.splitBg; border.color: Theme.splitBorder; anchors.verticalCenter: parent.verticalCenter }
            Text { text: "split selected"; font.pixelSize: Theme.fontSmall; color: Theme.textMuted }
        }
        Row {
            spacing: 5
            Rectangle { width: 8; height: 8; radius: 4; color: Theme.customDot; anchors.verticalCenter: parent.verticalCenter }
            Text { text: "custom settings"; font.pixelSize: Theme.fontSmall; color: Theme.textMuted }
        }
        Item { Layout.fillWidth: true }
        Text {
            text: "Checkbox runs/skips · click a cell to edit its settings (Ctrl/Shift for several)"
            font.pixelSize: Theme.fontSmall
            color: Theme.textMuted
            elide: Text.ElideLeft
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignRight
        }
    }
}
