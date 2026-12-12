import QtQuick 2.15
import BenchKit.Theme 1.0
import SiBench.Widgets 1.0

RegisterDetailForm {
    readonly property var vm: app.detail
    readonly property var shortcuts: app.registerShortcuts

    mode: vm.mode
    titleLabel.text: vm.title
    favoriteButton.iconName: vm.isFavorite ? "starFilled" : "star"
    favoriteButton.tip: vm.isFavorite ? "Remove from favorites" : "Add to favorites"
    favoriteButton.onClicked: shortcuts.toggleFavorite()
    accessChip.text: vm.accessText
    accessChip.tone: SiTheme.accessTone(vm.accessKey)
    metaLabel.text: vm.metaText
    chipLabel.text: vm.chipShort || " "   // a space keeps the line's height with no chip, so the header doesn't jump
    descriptionLabel.text: vm.description

    // `value`, not `text`: a watch poll or an action updating this register would reset what's being typed.
    // Writing shows the read-back value once it comes; another register or format shows its value at once.
    valueField.value: vm.valueText
    valueField.enabled: vm.canWrite || vm.canRead
    // Enter does what the Write button does, and only when it's enabled (it wrote while busy, or tried a
    // read-only register)
    valueField.onAccepted: if (writeButton.enabled) write()
    readonly property string shownRegister: vm.title
    onShownRegisterChanged: valueField.takeValue()
    function write() {
        var text = valueField.text
        valueField.edited = false   // before writing: the read-back can come at once
        vm.write(text)
    }
    formatControl.currentIndex: vm.formatIndex
    formatControl.onActivated: {
        vm.setFormatIndex(index)
        valueField.takeValue()
    }
    readButton.enabled: vm.canRead && !vm.busy
    readButton.busy: vm.busy
    readButton.onClicked: {
        vm.read()
        valueField.takeValue()
    }
    readButton.tip: "Read the register · " + app.palette.shortcutMap["read"]
    writeButton.enabled: vm.canWrite && !vm.busy
    writeButton.onClicked: write()

    bitValueLabel.text: vm.hasValue ? vm.valueText : "not read"
    bitGrid.bitValues: vm.bitValues
    bitGrid.fieldBits: vm.fieldBits
    bitGrid.interactive: vm.canWrite && vm.hasValue
    bitGrid.onBitClicked: {
        valueField.edited = false
        vm.toggleBit(bit)
    }

    fieldsCountChip.text: vm.fieldCount + (vm.fieldCount === 1 ? " field" : " fields")
    fieldsTable.model: vm.fields
    fieldsTable.canWrite: vm.canWrite
    fieldsTable.showCalculated: vm.showCalculated
    fieldsTable.widestValue: vm.widestFieldValue
    fieldsTable.onValueEdited: vm.setFieldValue(row, text)
    fieldsTable.onNoteEdited: vm.setNote(fullName, text)
    fieldsTable.onWatchClicked: shortcuts.addToWatch(vm.fields.get(row).fullName)
    fieldsTable.onLoggerClicked: shortcuts.addToLogger(vm.fields.get(row).fullName)
    fieldsTable.onFormulaClicked: shortcuts.editFormula(vm.fields.get(row).fullName)
    saveActionButton.enabled: vm.hasValue
    saveActionButton.onClicked: shortcuts.saveToActions()

    peripheralTitle.text: vm.title
    peripheralBody.text: vm.description + " · " + vm.registerCount + " registers"
    readPeripheralButton.enabled: vm.canRead && !app.readAll.isOpen
    readPeripheralButton.onClicked: shortcuts.readPeripheral()
}
