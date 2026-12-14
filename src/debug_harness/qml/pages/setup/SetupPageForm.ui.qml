import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// The Setup page (H-CFG-1..6): one configuration for the session or a one-shot run. Labels above fields; each
// field's problem below it.
Item {
    id: root

    property alias positionBox: positionBox
    property alias positionNote: positionNote
    property alias dutKindBox: dutKindBox
    property alias dutConfigField: dutConfigField
    property alias dutConfigError: dutConfigError
    property alias stationConfigField: stationConfigField
    property alias stationConfigError: stationConfigError
    property alias realSerialBox: realSerialBox
    property alias powerUpBox: powerUpBox
    property alias powerSwitchBox: powerSwitchBox
    property alias rolesField: rolesField
    property alias rolesError: rolesError
    property alias resetInstrumentsBox: resetInstrumentsBox
    property alias calibrationBox: calibrationBox
    property alias simulatedBox: simulatedBox
    property alias temperatureField: temperatureField
    property alias temperatureError: temperatureError
    property alias soakField: soakField
    property alias soakError: soakError
    property alias toleranceField: toleranceField
    property alias toleranceError: toleranceError
    property alias timeoutField: timeoutField
    property alias timeoutError: timeoutError
    property alias returnToRoomBox: returnToRoomBox
    property alias rfPortBox: rfPortBox
    property alias hfxoModeBox: hfxoModeBox
    property alias hfxoFrequencyField: hfxoFrequencyField
    property alias hfxoFrequencyError: hfxoFrequencyError
    property alias tempCompensationBox: tempCompensationBox
    property alias dcdcModeBox: dcdcModeBox
    property alias ctuneField: ctuneField
    property alias ctuneError: ctuneError
    property alias ctuneFromHwBox: ctuneFromHwBox
    property alias dbEnabledBox: dbEnabledBox
    property alias dbQueueField: dbQueueField
    property alias dbQueueError: dbQueueError
    property alias dbCredentialField: dbCredentialField
    property alias dbCredentialError: dbCredentialError
    property alias outputDirField: outputDirField
    property alias outputDirError: outputDirError
    property alias reloadDirsField: reloadDirsField
    property alias reloadDirsError: reloadDirsError
    property alias railsSource: railsSource
    property alias railsRepeater: railsRepeater
    property alias problemLabel: problemLabel

    ScrollView {
        id: scroll
        anchors.fill: parent
        clip: true
        ScrollBar.vertical: AppScrollBar { }      // themed, dark mode included
        contentWidth: availableWidth

        ColumnLayout {
            width: scroll.availableWidth
            spacing: Theme.s3

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: Theme.s4
                Layout.leftMargin: Theme.s4
                Layout.rightMargin: Theme.s4
                Text {
                    text: "Setup"
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fontTitle
                    font.weight: Font.DemiBold
                    color: Theme.textPrimary
                }
                Item {
                    Layout.fillWidth: true
                }
                Text {
                    id: problemLabel
                    objectName: "setupProblems"
                    text: "2 problems"
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fontSm
                    color: Theme.dangerFg
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: Theme.s4
                Layout.rightMargin: Theme.s4
                Layout.bottomMargin: Theme.s4
                spacing: Theme.s3

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    Layout.alignment: Qt.AlignTop
                    spacing: Theme.s3
                    Card {
                        Layout.fillWidth: true
                        implicitHeight: dutColumn.implicitHeight + 2 * Theme.s4
                        ColumnLayout {
                            id: dutColumn
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: Theme.s4
                            spacing: Theme.s3
                            Text {
                                text: "DUT"
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontHeading
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "Position"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppComboBox {
                                    id: positionBox
                                    objectName: "positionBox"
                                    Layout.fillWidth: true
                                    accessibleName: "Position"
                                    model: ["Position"]
                                }
                                Text {
                                    id: positionNote
                                    objectName: "positionNote"
                                    Layout.fillWidth: true
                                    text: "Close the session on position 1 first"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.textMuted
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "Kind"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppComboBox {
                                    id: dutKindBox
                                    objectName: "dutKindBox"
                                    Layout.fillWidth: true
                                    accessibleName: "Kind"
                                    model: ["Kind"]
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "DUT config"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: dutConfigField
                                    objectName: "dutConfigField"
                                    Layout.fillWidth: true
                                    placeholderText: "DUT config"
                                    mono: true
                                }
                                Text {
                                    id: dutConfigError
                                    objectName: "dutConfigError"
                                    Layout.fillWidth: true
                                    text: "Enter a number"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "Station config"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: stationConfigField
                                    objectName: "stationConfigField"
                                    Layout.fillWidth: true
                                    placeholderText: "Station config"
                                    mono: true
                                }
                                Text {
                                    id: stationConfigError
                                    objectName: "stationConfigError"
                                    Layout.fillWidth: true
                                    text: "No station config"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                            AppCheckBox {
                                id: realSerialBox
                                objectName: "realSerialBox"
                                text: "Use the DUT's real serial number"
                            }
                            AppCheckBox {
                                id: powerUpBox
                                objectName: "powerUpBox"
                                text: "Power up the DUT"
                            }
                            AppCheckBox {
                                id: powerSwitchBox
                                objectName: "powerSwitchBox"
                                text: "Use the power switch"
                            }
                        }
                    }
                    // Sized from the column's laid-out height, not its implicitHeight: the wrapped rails line's
                    // height follows the width it gets, and reading a layout's implicitHeight while that settles
                    // makes the layout recompute mid-binding, which Qt reported as a binding loop here. The column
                    // is anchored with no height, so its height is its implicitHeight once laid out: nothing moves.
                    Card {
                        Layout.fillWidth: true
                        implicitHeight: powerColumn.height + 2 * Theme.s4
                        ColumnLayout {
                            id: powerColumn
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: Theme.s4
                            spacing: Theme.s2
                            Text {
                                text: "Power"
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontHeading
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            Text {
                                id: railsSource
                                Layout.fillWidth: true
                                text: "Rails and supply channels from Station default (LAB-FAKE-01_DUTConfiguration_EFR32.json)"
                                wrapMode: Text.WordWrap
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontXs
                                color: Theme.textMuted
                            }
                            RailHeader {
                                Layout.fillWidth: true
                            }
                            Repeater {
                                id: railsRepeater
                                delegate: RailRow {
                                    Layout.fillWidth: true
                                }
                            }
                        }
                    }
                    Card {
                        Layout.fillWidth: true
                        implicitHeight: instrumentsColumn.implicitHeight + 2 * Theme.s4
                        ColumnLayout {
                            id: instrumentsColumn
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: Theme.s4
                            spacing: Theme.s3
                            Text {
                                text: "Instruments"
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontHeading
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "Roles (comma-separated)"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: rolesField
                                    objectName: "rolesField"
                                    Layout.fillWidth: true
                                    placeholderText: "Roles (comma-separated)"
                                }
                                Text {
                                    id: rolesError
                                    objectName: "rolesError"
                                    Layout.fillWidth: true
                                    text: "Enter a number"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                            AppCheckBox {
                                id: resetInstrumentsBox
                                objectName: "resetInstrumentsBox"
                                text: "Reset instruments when the session opens"
                            }
                            AppCheckBox {
                                id: calibrationBox
                                objectName: "calibrationBox"
                                text: "Use calibration"
                            }
                        }
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    Layout.alignment: Qt.AlignTop
                    spacing: Theme.s3
                    Card {
                        Layout.fillWidth: true
                        implicitHeight: chamberColumn.implicitHeight + 2 * Theme.s4
                        ColumnLayout {
                            id: chamberColumn
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: Theme.s4
                            spacing: Theme.s3
                            Text {
                                text: "Chamber"
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontHeading
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            AppCheckBox {
                                id: simulatedBox
                                objectName: "simulatedBox"
                                text: "Simulated (no physical temperature change)"
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "Temperature (°C)"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: temperatureField
                                    objectName: "temperatureField"
                                    Layout.fillWidth: true
                                    placeholderText: "Temperature (°C)"
                                    mono: true
                                }
                                Text {
                                    id: temperatureError
                                    objectName: "temperatureError"
                                    Layout.fillWidth: true
                                    text: "Enter a number"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "Soak (min)"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: soakField
                                    objectName: "soakField"
                                    Layout.fillWidth: true
                                    placeholderText: "Soak (min)"
                                    mono: true
                                }
                                Text {
                                    id: soakError
                                    objectName: "soakError"
                                    Layout.fillWidth: true
                                    text: "Enter a number"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "Tolerance (°C)"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: toleranceField
                                    objectName: "toleranceField"
                                    Layout.fillWidth: true
                                    placeholderText: "Tolerance (°C)"
                                    mono: true
                                }
                                Text {
                                    id: toleranceError
                                    objectName: "toleranceError"
                                    Layout.fillWidth: true
                                    text: "Enter a number"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "Timeout (min)"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: timeoutField
                                    objectName: "timeoutField"
                                    Layout.fillWidth: true
                                    placeholderText: "Timeout (min)"
                                    mono: true
                                }
                                Text {
                                    id: timeoutError
                                    objectName: "timeoutError"
                                    Layout.fillWidth: true
                                    text: "Enter a number"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                            AppCheckBox {
                                id: returnToRoomBox
                                objectName: "returnToRoomBox"
                                text: "Return to room temperature at the end (25 °C)"
                            }
                        }
                    }
                    Card {
                        Layout.fillWidth: true
                        implicitHeight: hardwareColumn.implicitHeight + 2 * Theme.s4
                        ColumnLayout {
                            id: hardwareColumn
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: Theme.s4
                            spacing: Theme.s3
                            Text {
                                text: "Hardware"
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontHeading
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "RF port"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppComboBox {
                                    id: rfPortBox
                                    objectName: "rfPortBox"
                                    Layout.fillWidth: true
                                    accessibleName: "RF port"
                                    model: ["RF port"]
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "HFXO mode"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppComboBox {
                                    id: hfxoModeBox
                                    objectName: "hfxoModeBox"
                                    Layout.fillWidth: true
                                    accessibleName: "HFXO mode"
                                    model: ["HFXO mode"]
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "HFXO frequency (MHz)"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: hfxoFrequencyField
                                    objectName: "hfxoFrequencyField"
                                    Layout.fillWidth: true
                                    placeholderText: "HFXO frequency (MHz)"
                                    mono: true
                                }
                                Text {
                                    id: hfxoFrequencyError
                                    objectName: "hfxoFrequencyError"
                                    Layout.fillWidth: true
                                    text: "Enter a number"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                            AppCheckBox {
                                id: tempCompensationBox
                                objectName: "tempCompensationBox"
                                text: "Temperature compensation"
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "DC-DC mode"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppComboBox {
                                    id: dcdcModeBox
                                    objectName: "dcdcModeBox"
                                    Layout.fillWidth: true
                                    accessibleName: "DC-DC mode"
                                    model: ["DC-DC mode"]
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "CTUNE code"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: ctuneField
                                    objectName: "ctuneField"
                                    Layout.fillWidth: true
                                    placeholderText: "CTUNE code"
                                    mono: true
                                }
                                Text {
                                    id: ctuneError
                                    objectName: "ctuneError"
                                    Layout.fillWidth: true
                                    text: "Enter a number"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                            AppCheckBox {
                                id: ctuneFromHwBox
                                objectName: "ctuneFromHwBox"
                                text: "Set CTUNE from the hardware config"
                            }
                        }
                    }
                    Card {
                        Layout.fillWidth: true
                        implicitHeight: resultsAndOutputColumn.implicitHeight + 2 * Theme.s4
                        ColumnLayout {
                            id: resultsAndOutputColumn
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: Theme.s4
                            spacing: Theme.s3
                            Text {
                                text: "Results and output"
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontHeading
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            AppCheckBox {
                                id: dbEnabledBox
                                objectName: "dbEnabledBox"
                                text: "Send results to the database"
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "Queue"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: dbQueueField
                                    objectName: "dbQueueField"
                                    Layout.fillWidth: true
                                    placeholderText: "Queue"
                                }
                                Text {
                                    id: dbQueueError
                                    objectName: "dbQueueError"
                                    Layout.fillWidth: true
                                    text: "Enter a number"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "Credential"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: dbCredentialField
                                    objectName: "dbCredentialField"
                                    Layout.fillWidth: true
                                    placeholderText: "Credential"
                                }
                                Text {
                                    id: dbCredentialError
                                    objectName: "dbCredentialError"
                                    Layout.fillWidth: true
                                    text: "Enter a number"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "Output folder"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: outputDirField
                                    objectName: "outputDirField"
                                    Layout.fillWidth: true
                                    placeholderText: "Output folder"
                                    mono: true
                                }
                                Text {
                                    id: outputDirError
                                    objectName: "outputDirError"
                                    Layout.fillWidth: true
                                    text: "Enter a number"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s1
                                Text {
                                    text: "Reload folders"
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.textMuted
                                }
                                AppTextField {
                                    id: reloadDirsField
                                    objectName: "reloadDirsField"
                                    Layout.fillWidth: true
                                    placeholderText: "None (separate folders with ;)"
                                    mono: true
                                }
                                Text {
                                    id: reloadDirsError
                                    objectName: "reloadDirsError"
                                    Layout.fillWidth: true
                                    text: "Each folder once"
                                    wrapMode: Text.WordWrap
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fontXs
                                    color: Theme.dangerFg
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
