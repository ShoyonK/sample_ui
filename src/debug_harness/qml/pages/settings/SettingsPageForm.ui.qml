import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import BenchKit.Theme 1.0
import BenchKit.Components 1.0

// The Settings page (section 9.3): the station's address, and how the window looks.
Item {
    id: root

    property alias hostField: hostField
    property alias hostError: hostError
    property alias portField: portField
    property alias portError: portError
    property alias addressNote: addressNote
    property alias defaultsButton: defaultsButton
    property alias revertButton: revertButton
    property alias saveButton: saveButton
    property alias darkBox: darkBox
    property alias zoomOutButton: zoomOutButton
    property alias zoomLabel: zoomLabel
    property alias zoomInButton: zoomInButton
    property alias zoomResetButton: zoomResetButton

    ScrollView {
        id: scroll
        anchors.fill: parent
        clip: true
        ScrollBar.vertical: AppScrollBar { }
        contentWidth: availableWidth

        ColumnLayout {
            width: Math.min(scroll.availableWidth, Theme.px(640) + Theme.s4 * 2)
            spacing: Theme.s3

            Text {
                Layout.topMargin: Theme.s4
                Layout.leftMargin: Theme.s4
                text: "Settings"
                font.family: Theme.fontUi
                font.pixelSize: Theme.fontTitle
                font.weight: Font.DemiBold
                color: Theme.textPrimary
            }

            Card {
                Layout.fillWidth: true
                Layout.leftMargin: Theme.s4
                Layout.rightMargin: Theme.s4
                Layout.preferredHeight: stationColumn.implicitHeight + Theme.s3 * 2

                ColumnLayout {
                    id: stationColumn
                    anchors.fill: parent
                    anchors.margins: Theme.s3
                    spacing: Theme.s2

                    Text {
                        text: "Station"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontHeading
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s3
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignTop
                            spacing: Theme.s1
                            Text {
                                text: "Host"
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontSm
                                color: Theme.textMuted
                            }
                            AppTextField {
                                id: hostField
                                objectName: "stationHostField"
                                Layout.fillWidth: true
                                placeholderText: "127.0.0.1"
                                mono: true
                            }
                            Text {
                                id: hostError
                                objectName: "stationHostError"
                                Layout.fillWidth: true
                                text: "Enter the station's host name or IP address"
                                wrapMode: Text.WordWrap
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontXs
                                color: Theme.dangerFg
                            }
                        }
                        ColumnLayout {
                            Layout.preferredWidth: Theme.px(120)
                            Layout.maximumWidth: Theme.px(120)
                            Layout.alignment: Qt.AlignTop
                            spacing: Theme.s1
                            Text {
                                text: "Port"
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontSm
                                color: Theme.textMuted
                            }
                            AppTextField {
                                id: portField
                                objectName: "stationPortField"
                                Layout.fillWidth: true
                                placeholderText: "47800"
                                mono: true
                            }
                            Text {
                                id: portError
                                objectName: "stationPortError"
                                Layout.fillWidth: true
                                text: "Enter a port number"
                                wrapMode: Text.WordWrap
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fontXs
                                color: Theme.dangerFg
                            }
                        }
                    }
                    Text {
                        id: addressNote
                        objectName: "stationAddressNote"
                        Layout.fillWidth: true
                        text: "Saved: 127.0.0.1:47800, used when the harness starts."
                        wrapMode: Text.WordWrap
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontXs
                        color: Theme.textMuted
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        AppButton {
                            id: defaultsButton
                            objectName: "stationDefaultsButton"
                            text: "Use Defaults"
                            small: true
                        }
                        Item {
                            Layout.fillWidth: true
                        }
                        AppButton {
                            id: revertButton
                            objectName: "stationRevertButton"
                            text: "Revert"
                            small: true
                        }
                        AppButton {
                            id: saveButton
                            objectName: "stationSaveButton"
                            text: "Save"
                            iconName: "save"
                            variant: "primary"
                            small: true
                        }
                    }
                }
            }

            Card {
                Layout.fillWidth: true
                Layout.leftMargin: Theme.s4
                Layout.rightMargin: Theme.s4
                Layout.bottomMargin: Theme.s4
                Layout.preferredHeight: lookColumn.implicitHeight + Theme.s3 * 2

                ColumnLayout {
                    id: lookColumn
                    anchors.fill: parent
                    anchors.margins: Theme.s3
                    spacing: Theme.s2

                    Text {
                        text: "Appearance"
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fontHeading
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    AppCheckBox {
                        id: darkBox
                        objectName: "darkModeBox"
                        text: "Dark mode"
                    }
                    RowLayout {
                        spacing: Theme.s2
                        Text {
                            text: "Text size"
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fontSm
                            color: Theme.textPrimary
                        }
                        AppButton {
                            id: zoomOutButton
                            objectName: "zoomOutButton"
                            text: "Smaller"
                            iconOnly: true
                            iconName: "down"
                            small: true
                        }
                        Text {
                            id: zoomLabel
                            objectName: "zoomLabel"
                            Layout.preferredWidth: Theme.px(44)
                            horizontalAlignment: Text.AlignHCenter
                            text: "100%"
                            font.family: Theme.fontMono
                            font.pixelSize: Theme.fontSm
                            color: Theme.textPrimary
                        }
                        AppButton {
                            id: zoomInButton
                            objectName: "zoomInButton"
                            text: "Larger"
                            iconOnly: true
                            iconName: "up"
                            small: true
                        }
                        AppButton {
                            id: zoomResetButton
                            objectName: "zoomResetButton"
                            text: "Reset"
                            small: true
                        }
                    }
                }
            }
        }
    }
}
