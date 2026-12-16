import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import SequenceEditor 1.0

// Whole editor screen: toolbar, two panes, status bar. Pure layout and
// bindings; Main.qml feeds the data properties and connects the panel signals.
Rectangle {
    id: root
    width: 1600
    height: 1000
    color: Theme.window

    // ---- data (DesignData defaults let Design Studio render without Python)
    property string sequenceName: DesignData.sequenceName
    property string filePath: DesignData.filePath
    property bool dirty: DesignData.dirty
    property string startupInfo: DesignData.startupInfo
    property string statusText: DesignData.statusText
    property bool hasErrors: DesignData.hasErrors
    property var defaults: DesignData.defaults
    property string releaseDir: DesignData.releaseDir
    property var conditions: DesignData.conditions
    property string selectedCondition: DesignData.selectedCondition
    property string selectedConditionLabel: DesignData.selectedConditionLabel
    property bool selectedIsSweep: DesignData.selectedIsSweep
    property var conditionDetail: DesignData.conditionDetail
    property var rules: DesignData.rules
    property var tags: DesignData.tags
    property var coverageHeader: DesignData.coverageHeader
    property var coverage: DesignData.coverage
    property string coverageInfo: DesignData.coverageInfo
    property string coverageEmpty: DesignData.coverageEmpty
    property int runCount: DesignData.runCount
    property int tempChanges: DesignData.tempChanges
    property string duration: DesignData.duration
    property var runPlan: DesignData.runPlan
    property var cellPanel: DesignData.cellPanel
    property bool darkMode: false
    property string zoomText: "100%"

    // ---- panels exposed for wiring in Main.qml
    property alias toolbar: toolbar
    property alias defaultsPanel: defaultsPanel
    property alias conditionsPanel: conditionsPanel
    property alias rulesPanel: rulesPanel
    property alias coveragePanel: coveragePanel
    property alias cellSettingsPanel: cellSettingsPanel

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Toolbar {
            id: toolbar
            Layout.fillWidth: true
            sequenceName: root.sequenceName
            dirty: root.dirty
            statusText: root.statusText
            hasErrors: root.hasErrors
            darkMode: root.darkMode
        }

        SplitView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            orientation: Qt.Horizontal

            handle: Rectangle {
                implicitWidth: 6
                color: SplitHandle.hovered || SplitHandle.pressed ? Theme.borderStrong : Theme.border
                Rectangle {
                    anchors.centerIn: parent
                    width: 2
                    height: 32
                    radius: 1
                    color: Theme.textFaint
                }
            }

            // ================= left pane: define =================
            ScrollView {
                id: leftScroll
                // ~560 px at scale 1, but never more than 40% of the window
                SplitView.preferredWidth: Math.max(Theme.leftPaneMin, Math.min(560, root.width * 0.4))
                SplitView.minimumWidth: Theme.leftPaneMin
                clip: true
                contentWidth: Math.max(availableWidth, Theme.leftContentMin)

                ColumnLayout {
                    width: Math.max(leftScroll.availableWidth, Theme.leftContentMin)
                    spacing: 12

                    Item { implicitHeight: 2 }

                    DefaultsPanel {
                        id: defaultsPanel
                        Layout.fillWidth: true
                        Layout.leftMargin: 14
                        Layout.rightMargin: 14
                        defaults: root.defaults
                        releaseDir: root.releaseDir
                    }

                    ConditionsPanel {
                        id: conditionsPanel
                        Layout.fillWidth: true
                        Layout.leftMargin: 14
                        Layout.rightMargin: 14
                        conditions: root.conditions
                        selectedCondition: root.selectedCondition
                        selectedConditionLabel: root.selectedConditionLabel
                        selectedIsSweep: root.selectedIsSweep
                        conditionDetail: root.conditionDetail
                    }

                    RulesPanel {
                        id: rulesPanel
                        Layout.fillWidth: true
                        Layout.leftMargin: 14
                        Layout.rightMargin: 14
                        rules: root.rules
                    }

                    Item { implicitHeight: 2 }
                }
            }

            // ================= right pane: check =================
            // Vertical split: drag the bar between Coverage and the bottom row.
            SplitView {
                id: rightSplit
                SplitView.fillWidth: true
                SplitView.minimumWidth: Theme.rightPaneMin
                orientation: Qt.Vertical

                handle: Rectangle {
                    implicitHeight: 8
                    color: SplitHandle.hovered || SplitHandle.pressed ? Theme.divider : Theme.window
                    Rectangle {
                        anchors.centerIn: parent
                        width: 40
                        height: 3
                        radius: 1.5
                        color: SplitHandle.hovered || SplitHandle.pressed ? Theme.borderStrong : Theme.border
                    }
                }

                Item {
                    SplitView.preferredHeight: Math.round(root.height * 0.5)
                    SplitView.minimumHeight: 200

                    CoveragePanel {
                        id: coveragePanel
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 14
                        anchors.topMargin: 14
                        anchors.bottomMargin: 4
                        tags: root.tags
                        coverageHeader: root.coverageHeader
                        coverage: root.coverage
                        coverageInfo: root.coverageInfo
                        coverageEmpty: root.coverageEmpty
                    }
                }

                Item {
                    SplitView.fillHeight: true
                    SplitView.minimumHeight: 160

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 14
                        anchors.topMargin: 4
                        anchors.bottomMargin: 14
                        spacing: 12

                        RunPlanPanel {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.preferredWidth: 2   // run plan : cell settings = 2 : 3
                            runCount: root.runCount
                            tempChanges: root.tempChanges
                            duration: root.duration
                            runPlan: root.runPlan
                        }

                        CellSettingsPanel {
                            id: cellSettingsPanel
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.preferredWidth: 3
                            cellPanel: root.cellPanel
                        }
                    }
                }
            }
        }

        StatusBar {
            Layout.fillWidth: true
            filePath: root.filePath
            dirty: root.dirty
            startupInfo: root.startupInfo
            zoomText: root.zoomText
        }
    }
}
