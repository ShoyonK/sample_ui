pragma Singleton
import QtQuick 2.15

// Sample data used as default property values in the .ui.qml forms, so every
// form renders in Qt Design Studio without the Python backend. At runtime,
// Main.qml binds the forms to `backend` instead and this data is unused.
QtObject {
    readonly property string sequenceName: "Debug_Sequence"
    readonly property string filePath: "master_sequences/debug/Debug_Sequence.xml"
    readonly property bool dirty: true
    readonly property string startupInfo: "Started in 2.4 s (unpack 1.2 s · load 1.2 s)"
    readonly property string statusText: "✓ Valid · 1 warning"
    readonly property bool hasErrors: false

    readonly property string releaseDir: "C:/releases/char_5594"

    readonly property var defaults: [
        { key: "soak_min", label: "Soak", value: "5", unit: "min" },
        { key: "dut_position", label: "DUT pos", value: "1", unit: "" },
        { key: "VDD_DIG", label: "VDD_DIG", value: "1.8", unit: "V" },
        { key: "VDD_VREG", label: "VDD_VREG", value: "3", unit: "V" },
        { key: "VDD_IO", label: "VDD_IO", value: "3.3", unit: "V" },
        { key: "VDD_PA", label: "VDD_PA", value: "3.3", unit: "V" },
        { key: "VDD_RF", label: "VDD_RF", value: "3.3", unit: "V" },
        { key: "VDD_ANA", label: "VDD_ANA", value: "3.3", unit: "V" }
    ]

    readonly property var conditions: [
        {"name": "cold", "label": "cold", "isSweep": false, "temp": "-40 °C", "overrides": [], "selected": false},
        {"name": "sweep:s1", "label": "Sweep", "isSweep": true, "temp": "-30 → -14 °C · step 2 · 9 temps", "overrides": ["IO 3 V"], "selected": false},
        {"name": "rt", "label": "rt", "isSweep": false, "temp": "25 °C", "overrides": [], "selected": false},
        {"name": "50C", "label": "", "isSweep": false, "temp": "50 °C", "overrides": ["Soak 1 min", "DIG 1 V", "VREG 1 V", "IO 1 V", "PA 1 V", "RF 1 V", "ANA 1 V", "DEC 1 V"], "selected": true},
        {"name": "hot", "label": "hot", "isSweep": false, "temp": "85 °C", "overrides": [], "selected": false},
        {"name": "hot_low_io", "label": "hot_low_io", "isSweep": false, "temp": "85 °C", "overrides": ["IO 3 V"], "selected": false}
    ]
    readonly property string selectedCondition: "50C"
    readonly property var conditionDetail: [
        {"key": "Temperature", "value": "50 °C", "override": true},
        {"key": "Soak", "value": "1 min", "override": true},
        {"key": "VDD_DIG", "value": "1 V", "override": true},
        {"key": "VDD_VREG", "value": "1 V", "override": true},
        {"key": "VDD_IO", "value": "1 V", "override": true},
        {"key": "VDD_PA", "value": "1 V", "override": true},
        {"key": "VDD_RF", "value": "1 V", "override": true},
        {"key": "VDD_ANA", "value": "1 V", "override": true},
        {"key": "VDD_DEC", "value": "1 V", "override": true}
    ]

    readonly property var rules: [
        { index: 0, match: "tag: rx", conds: ["all conditions"], splits: "A–F" },
        { index: 1, match: "tag: power", conds: ["rt", "hot_low_io"], splits: "A" },
        { index: 2, match: "test: debug_smoke", conds: ["rt"], splits: "A" },
        { index: 3, match: "tag: tx", conds: ["rt", "cold", "hot"], splits: "A, C, E" }
    ]

    readonly property var tags: ["All", "debug", "power", "rx", "tx"]
    readonly property var coverageHeader: [
        {"name": "cold", "label": "cold", "temp": "-40 °C", "ovr": [], "gridCols": 1, "span": 1.0, "colSelected": false},
        {"name": "-30C", "label": "", "temp": "-30 °C", "ovr": [{"key": "IO", "value": "3 V"}], "gridCols": 1, "span": 1.0, "colSelected": false},
        {"name": "-28C", "label": "", "temp": "-28 °C", "ovr": [{"key": "IO", "value": "3 V"}], "gridCols": 1, "span": 1.0, "colSelected": false},
        {"name": "-26C", "label": "", "temp": "-26 °C", "ovr": [{"key": "IO", "value": "3 V"}], "gridCols": 1, "span": 1.0, "colSelected": false},
        {"name": "-24C", "label": "", "temp": "-24 °C", "ovr": [{"key": "IO", "value": "3 V"}], "gridCols": 1, "span": 1.0, "colSelected": false},
        {"name": "-22C", "label": "", "temp": "-22 °C", "ovr": [{"key": "IO", "value": "3 V"}], "gridCols": 1, "span": 1.0, "colSelected": false},
        {"name": "-20C", "label": "", "temp": "-20 °C", "ovr": [{"key": "IO", "value": "3 V"}], "gridCols": 1, "span": 1.0, "colSelected": false},
        {"name": "-18C", "label": "", "temp": "-18 °C", "ovr": [{"key": "IO", "value": "3 V"}], "gridCols": 1, "span": 1.0, "colSelected": false},
        {"name": "-16C", "label": "", "temp": "-16 °C", "ovr": [{"key": "IO", "value": "3 V"}], "gridCols": 1, "span": 1.0, "colSelected": false},
        {"name": "-14C", "label": "", "temp": "-14 °C", "ovr": [{"key": "IO", "value": "3 V"}], "gridCols": 1, "span": 1.0, "colSelected": false},
        {"name": "rt", "label": "rt", "temp": "25 °C", "ovr": [], "gridCols": 1, "span": 1.0, "colSelected": false},
        {"name": "50C", "label": "", "temp": "50 °C", "ovr": [{"key": "Soak", "value": "1 min"}, {"key": "DIG", "value": "1 V"}, {"key": "VREG", "value": "1 V"}, {"key": "IO", "value": "1 V"}, {"key": "PA", "value": "1 V"}, {"key": "RF", "value": "1 V"}, {"key": "ANA", "value": "1 V"}, {"key": "DEC", "value": "1 V"}], "gridCols": 2, "span": 1.8, "colSelected": false},
        {"name": "hot", "label": "hot", "temp": "85 °C", "ovr": [], "gridCols": 1, "span": 1.0, "colSelected": true},
        {"name": "hot_low_io", "label": "hot_low_io", "temp": "85 °C", "ovr": [{"key": "IO", "value": "3 V"}], "gridCols": 1, "span": 1.0, "colSelected": false}
    ]
    readonly property var coverage: [
        {"name": "rx_sens", "tag": "rx", "rowSelected": true, "cells": [{"cond": "cold", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-30C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-28C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-26C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-24C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-22C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-20C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-18C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-16C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-14C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "rt", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "50C", "state": "rule", "span": 1.8, "selected": false, "custom": false}, {"cond": "hot", "state": "rule", "span": 1.0, "selected": true, "custom": true}, {"cond": "hot_low_io", "state": "rule", "span": 1.0, "selected": false, "custom": false}], "splits": [{"letter": "A", "active": true}, {"letter": "B", "active": true}, {"letter": "C", "active": true}, {"letter": "D", "active": true}, {"letter": "E", "active": true}, {"letter": "F", "active": true}]},
        {"name": "rx_blocking", "tag": "rx", "rowSelected": false, "cells": [{"cond": "cold", "state": "off", "span": 1.0, "selected": false, "custom": true}, {"cond": "-30C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-28C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-26C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-24C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-22C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-20C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-18C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-16C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-14C", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "rt", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "50C", "state": "rule", "span": 1.8, "selected": false, "custom": false}, {"cond": "hot", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "hot_low_io", "state": "rule", "span": 1.0, "selected": false, "custom": false}], "splits": [{"letter": "A", "active": true}, {"letter": "B", "active": true}, {"letter": "C", "active": true}, {"letter": "D", "active": true}, {"letter": "E", "active": true}, {"letter": "F", "active": true}]},
        {"name": "tx_power", "tag": "tx", "rowSelected": false, "cells": [{"cond": "cold", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "-30C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-28C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-26C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-24C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-22C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-20C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-18C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-16C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-14C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "rt", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "50C", "state": "", "span": 1.8, "selected": false, "custom": false}, {"cond": "hot", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "hot_low_io", "state": "", "span": 1.0, "selected": false, "custom": false}], "splits": [{"letter": "A", "active": true}, {"letter": "B", "active": false}, {"letter": "C", "active": true}, {"letter": "D", "active": false}, {"letter": "E", "active": true}, {"letter": "F", "active": false}]},
        {"name": "active_current", "tag": "power", "rowSelected": false, "cells": [{"cond": "cold", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-30C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-28C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-26C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-24C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-22C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-20C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-18C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-16C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "-14C", "state": "", "span": 1.0, "selected": false, "custom": false}, {"cond": "rt", "state": "rule", "span": 1.0, "selected": false, "custom": false}, {"cond": "50C", "state": "", "span": 1.8, "selected": false, "custom": false}, {"cond": "hot", "state": "on", "span": 1.0, "selected": false, "custom": false}, {"cond": "hot_low_io", "state": "rule", "span": 1.0, "selected": false, "custom": false}], "splits": [{"letter": "A", "active": true}, {"letter": "B", "active": false}, {"letter": "C", "active": false}, {"letter": "D", "active": false}, {"letter": "E", "active": false}, {"letter": "F", "active": false}]}
    ]

    readonly property int runCount: 63
    readonly property int tempChanges: 2
    readonly property string duration: "4 h 09 m"
    // { temp, step, runs, conditions: [{ label, tests: [{ name, tag }] }] }, in run order
    readonly property var runPlan: [
        { temp: "25 °C", step: "step 1", runs: 3, conditions: [
            { label: "rt", tests: [
                { name: "T.RxLpwAdcSnrTest.01.LPW.0001.0000.0000.0000", tag: "rx" },
                { name: "T.TxPowerTest.01.HPW.0001.0000.0000.0000", tag: "tx" },
                { name: "T.GpPmonTest.01.LPW.0001.0000.0000.0000", tag: "power" }] }] },
        { temp: "85 °C", step: "step 2", runs: 3, conditions: [
            { label: "hot", tests: [
                { name: "T.RxLpwAdcSnrTest.01.LPW.0001.0000.0000.0000", tag: "rx" },
                { name: "T.TxPowerTest.01.HPW.0001.0000.0000.0000", tag: "tx" }] },
            { label: "hot_low_io", tests: [
                { name: "T.GpPmonTest.01.LPW.0001.0000.0000.0000", tag: "power" }] }] }
    ]
    readonly property var cellPanel: {"empty": false, "title": "T.RxLpwAdcSnrTest.01.LPW.0001.0000.0000.0000  @  hot", "subtitle": "85 °C · runs on splits A–F", "idle": "", "sections": [{"name": "MEAS_SETTINGS", "props": [{"name": "DMM_AutoRange", "key": "MEAS_SETTINGS.DMM_AutoRange", "value": "True", "mixed": false, "overridden": false, "hint": "default True · Boolean"}, {"name": "DC_meas_AvgNum", "key": "MEAS_SETTINGS.DC_meas_AvgNum", "value": "40", "mixed": false, "overridden": true, "hint": "default 20 · Int32"}]}, {"name": "RADIO", "props": [{"name": "PHY", "key": "RADIO.PHY", "value": "PHY_Bluetooth_1M_prod", "mixed": false, "overridden": false, "hint": "default PHY_Bluetooth_1M_prod · String"}, {"name": "DUT_Frequency_Hz", "key": "RADIO.DUT_Frequency_Hz", "value": "[2402e6, 2440e6, 2480e6]", "mixed": false, "overridden": false, "hint": "default [2402e6, 2440e6, 2480e6] · List[Double]"}]}], "rowLabel": "T.RxLpwAdcSnrTest.01.LPW.0001.0000.0000.0000 at every condition"}
    readonly property var conditionChoices: [{"id": "sweep:s1", "label": "Sweep -30 → -14 °C · step 2 (whole sweep)"}, {"id": "cold", "label": "cold"}, {"id": "-30C", "label": "-30 °C"}, {"id": "-28C", "label": "-28 °C"}, {"id": "-26C", "label": "-26 °C"}, {"id": "-24C", "label": "-24 °C"}, {"id": "-22C", "label": "-22 °C"}, {"id": "-20C", "label": "-20 °C"}, {"id": "-18C", "label": "-18 °C"}, {"id": "-16C", "label": "-16 °C"}, {"id": "-14C", "label": "-14 °C"}, {"id": "rt", "label": "rt"}, {"id": "50C", "label": "50 °C"}, {"id": "hot", "label": "hot"}, {"id": "hot_low_io", "label": "hot_low_io"}]
    readonly property string selectedConditionLabel: "50 °C"
    readonly property string coverageInfo: "7 tests"
    readonly property string coverageEmpty: ""
    readonly property bool selectedIsSweep: false
    readonly property var headerSample: {"name": "50C", "label": "", "temp": "50 °C", "ovr": [{"key": "Soak", "value": "1 min"}, {"key": "DIG", "value": "1 V"}, {"key": "VREG", "value": "1 V"}, {"key": "IO", "value": "1 V"}, {"key": "PA", "value": "1 V"}, {"key": "RF", "value": "1 V"}, {"key": "ANA", "value": "1 V"}, {"key": "DEC", "value": "1 V"}], "gridCols": 2, "span": 1.8, "colSelected": false}
    readonly property var validation: [
        { level: "ok", text: "All tests have at least one condition and one split" },
        { level: "ok", text: "Rail values within DUT limits" },
        { level: "warn", text: "2 manual overrides differ from rules (rx_blocking @ cold, active_current @ hot)" }
    ]

    readonly property var conditionNames: ["rt", "cold", "hot", "hot_low_io"]
    readonly property var testNames: ["rx_sens", "rx_blocking", "tx_power", "active_current"]
    readonly property var tagNames: ["debug", "power", "rx", "tx"]
    readonly property string workspaceRoot: "C:\\bench\\workspaces\\six_rf_workspace"
    readonly property var instanceChoices: [
        { name: "T.RxLpwAgcOptimizeTest.01.LPW.0001.0000.0000.0000", testClass: "RxLpwAgcOptimizeTest", description: "AGC optimize" },
        { name: "T.RxLpwGroupDelayTest.01.LPW.0001.0000.0000.0000", testClass: "RxLpwGroupDelayTest", description: "Group delay" }
    ]
    readonly property var splitLetters: ["A", "B", "C", "D", "E", "F"]
    readonly property var railNames: ["VDD_DIG", "VDD_VREG", "VDD_IO", "VDD_PA", "VDD_RF", "VDD_ANA", "VDD_DEC"]
    readonly property var overrideFields: [
        { key: "soak_min", label: "Soak (min)" }, { key: "VDD_DIG", label: "VDD_DIG (V)" },
        { key: "VDD_VREG", label: "VDD_VREG (V)" }, { key: "VDD_IO", label: "VDD_IO (V)" },
        { key: "VDD_PA", label: "VDD_PA (V)" }, { key: "VDD_RF", label: "VDD_RF (V)" },
        { key: "VDD_ANA", label: "VDD_ANA (V)" }, { key: "VDD_DEC", label: "VDD_DEC (V)" }
    ]

    readonly property string xml: "<ArrayOfTestSequence>\n  <TestSequence>\n    <TestSequenceName>Debug_Sequence</TestSequenceName>\n    ...\n  </TestSequence>\n</ArrayOfTestSequence>"
}
