import QtQuick 2.15

SetupPageForm {
    id: page
    readonly property var vm: app.setup

    positionBox.model: vm.choices["position"]
    positionBox.currentIndex: vm.choices["position"].indexOf(vm.values["position"])
    positionBox.onActivated: vm.setChoice("position", vm.choices["position"][index])
    positionBox.enabled: vm.positionLocked === ""
    positionNote.text: vm.positionLocked
    positionNote.visible: vm.positionLocked !== ""
    dutKindBox.model: vm.choices["dut_kind"]
    dutKindBox.currentIndex: vm.choices["dut_kind"].indexOf(vm.values["dut_kind"])
    dutKindBox.onActivated: vm.setChoice("dut_kind", vm.choices["dut_kind"][index])
    dutConfigField.value: vm.values["dut_config"]
    dutConfigField.invalid: !!vm.errors["dut_config"]
    dutConfigField.placeholderText: "Station default"
    dutConfigField.onTextEdited: {
        vm.setText("dut_config", dutConfigField.text)
        dutConfigField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    dutConfigError.text: vm.errors["dut_config"] || ""
    dutConfigError.visible: dutConfigError.text !== ""
    stationConfigField.value: vm.values["station_config"]
    stationConfigField.invalid: !!vm.errors["station_config"]
    stationConfigField.placeholderText: "Station default"
    stationConfigField.onTextEdited: {
        vm.setText("station_config", stationConfigField.text)
        stationConfigField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    stationConfigError.text: vm.errors["station_config"] || ""
    stationConfigError.visible: stationConfigError.text !== ""
    realSerialBox.checked: vm.values["real_serial_number"] === true
    realSerialBox.onToggled: vm.setFlag("real_serial_number", realSerialBox.checked)
    powerUpBox.checked: vm.values["power_up_dut"] === true
    powerUpBox.onToggled: vm.setFlag("power_up_dut", powerUpBox.checked)
    powerSwitchBox.checked: vm.values["use_power_switch"] === true
    powerSwitchBox.onToggled: vm.setFlag("use_power_switch", powerSwitchBox.checked)
    rolesField.value: vm.values["instrument_roles"]
    rolesField.invalid: !!vm.errors["instrument_roles"]
    rolesField.onTextEdited: {
        vm.setText("instrument_roles", rolesField.text)
        rolesField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    rolesError.text: vm.errors["instrument_roles"] || ""
    rolesError.visible: rolesError.text !== ""
    resetInstrumentsBox.checked: vm.values["reset_instruments"] === true
    resetInstrumentsBox.onToggled: vm.setFlag("reset_instruments", resetInstrumentsBox.checked)
    calibrationBox.checked: vm.values["calibration"] === true
    calibrationBox.onToggled: vm.setFlag("calibration", calibrationBox.checked)
    simulatedBox.checked: vm.values["chamber.simulated"] === true
    simulatedBox.onToggled: vm.setFlag("chamber.simulated", simulatedBox.checked)
    temperatureField.value: vm.values["chamber.temperature_c"]
    temperatureField.invalid: !!vm.errors["chamber.temperature_c"]
    temperatureField.onTextEdited: {
        vm.setText("chamber.temperature_c", temperatureField.text)
        temperatureField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    temperatureError.text: vm.errors["chamber.temperature_c"] || ""
    temperatureError.visible: temperatureError.text !== ""
    soakField.value: vm.values["chamber.soak_min"]
    soakField.invalid: !!vm.errors["chamber.soak_min"]
    soakField.onTextEdited: {
        vm.setText("chamber.soak_min", soakField.text)
        soakField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    soakError.text: vm.errors["chamber.soak_min"] || ""
    soakError.visible: soakError.text !== ""
    toleranceField.value: vm.values["chamber.tolerance_c"]
    toleranceField.invalid: !!vm.errors["chamber.tolerance_c"]
    toleranceField.onTextEdited: {
        vm.setText("chamber.tolerance_c", toleranceField.text)
        toleranceField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    toleranceError.text: vm.errors["chamber.tolerance_c"] || ""
    toleranceError.visible: toleranceError.text !== ""
    timeoutField.value: vm.values["chamber.timeout_min"]
    timeoutField.invalid: !!vm.errors["chamber.timeout_min"]
    timeoutField.onTextEdited: {
        vm.setText("chamber.timeout_min", timeoutField.text)
        timeoutField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    timeoutError.text: vm.errors["chamber.timeout_min"] || ""
    timeoutError.visible: timeoutError.text !== ""
    returnToRoomBox.checked: vm.values["chamber.return_to_room"] === true
    returnToRoomBox.onToggled: vm.setFlag("chamber.return_to_room", returnToRoomBox.checked)
    rfPortBox.model: vm.choices["hw.rf_port"]
    rfPortBox.currentIndex: vm.choices["hw.rf_port"].indexOf(vm.values["hw.rf_port"])
    rfPortBox.onActivated: vm.setChoice("hw.rf_port", vm.choices["hw.rf_port"][index])
    hfxoModeBox.model: vm.choices["hw.hfxo_mode"]
    hfxoModeBox.currentIndex: vm.choices["hw.hfxo_mode"].indexOf(vm.values["hw.hfxo_mode"])
    hfxoModeBox.onActivated: vm.setChoice("hw.hfxo_mode", vm.choices["hw.hfxo_mode"][index])
    hfxoFrequencyField.value: vm.values["hw.hfxo_frequency_mhz"]
    hfxoFrequencyField.invalid: !!vm.errors["hw.hfxo_frequency_mhz"]
    hfxoFrequencyField.onTextEdited: {
        vm.setText("hw.hfxo_frequency_mhz", hfxoFrequencyField.text)
        hfxoFrequencyField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    hfxoFrequencyError.text: vm.errors["hw.hfxo_frequency_mhz"] || ""
    hfxoFrequencyError.visible: hfxoFrequencyError.text !== ""
    tempCompensationBox.checked: vm.values["hw.temperature_compensation"] === true
    tempCompensationBox.onToggled: vm.setFlag("hw.temperature_compensation", tempCompensationBox.checked)
    dcdcModeBox.model: vm.choices["hw.dcdc_mode"]
    dcdcModeBox.currentIndex: vm.choices["hw.dcdc_mode"].indexOf(vm.values["hw.dcdc_mode"])
    dcdcModeBox.onActivated: vm.setChoice("hw.dcdc_mode", vm.choices["hw.dcdc_mode"][index])
    ctuneField.value: vm.values["hw.ctune_code"]
    ctuneField.invalid: !!vm.errors["hw.ctune_code"]
    ctuneField.onTextEdited: {
        vm.setText("hw.ctune_code", ctuneField.text)
        ctuneField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    ctuneError.text: vm.errors["hw.ctune_code"] || ""
    ctuneError.visible: ctuneError.text !== ""
    ctuneFromHwBox.checked: vm.values["hw.ctune_from_hwconfig"] === true
    ctuneFromHwBox.onToggled: vm.setFlag("hw.ctune_from_hwconfig", ctuneFromHwBox.checked)
    dbEnabledBox.checked: vm.values["db.enabled"] === true
    dbEnabledBox.onToggled: vm.setFlag("db.enabled", dbEnabledBox.checked)
    dbQueueField.value: vm.values["db.queue"]
    dbQueueField.invalid: !!vm.errors["db.queue"]
    dbQueueField.onTextEdited: {
        vm.setText("db.queue", dbQueueField.text)
        dbQueueField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    dbQueueError.text: vm.errors["db.queue"] || ""
    dbQueueError.visible: dbQueueError.text !== ""
    dbCredentialField.value: vm.values["db.credential_name"]
    dbCredentialField.invalid: !!vm.errors["db.credential_name"]
    dbCredentialField.onTextEdited: {
        vm.setText("db.credential_name", dbCredentialField.text)
        dbCredentialField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    dbCredentialError.text: vm.errors["db.credential_name"] || ""
    dbCredentialError.visible: dbCredentialError.text !== ""
    outputDirField.value: vm.values["output_dir"]
    outputDirField.invalid: !!vm.errors["output_dir"]
    outputDirField.onTextEdited: {
        vm.setText("output_dir", outputDirField.text)
        outputDirField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    outputDirError.text: vm.errors["output_dir"] || ""
    outputDirError.visible: outputDirError.text !== ""
    reloadDirsField.value: vm.values["reload_dirs"]
    reloadDirsField.invalid: !!vm.errors["reload_dirs"]
    reloadDirsField.onTextEdited: {
        vm.setText("reload_dirs", reloadDirsField.text)
        reloadDirsField.edited = false   // typed text is in the ViewModel: keep following it (a loaded profile)
    }
    reloadDirsError.text: vm.errors["reload_dirs"] || ""
    reloadDirsError.visible: reloadDirsError.text !== ""
    dbQueueField.enabled: vm.values["db.enabled"] === true
    dbCredentialField.enabled: vm.values["db.enabled"] === true
    soakField.enabled: vm.values["chamber.simulated"] !== true
    ctuneField.enabled: vm.values["hw.ctune_from_hwconfig"] !== true
    railsSource.text: vm.dutConfigSource !== "" ? "Rails and supply channels from " + vm.dutConfigSource
                                                : "No DUT config: choose the position and kind"
    railsRepeater.model: vm.rails
    problemLabel.text: vm.problemCount === 0 ? "" : vm.problemCount === 1 ? "1 problem"
                                                                      : vm.problemCount + " problems"
}
