"""Hardware safety: nothing writes the wrong DUT or register, and nothing reads a register whose read changes the
hardware unless the user asked for that read. Found in the third deep review."""

from sibench_ui.domains.history.service import WRITE
from sibench_ui.gateway.errors import ErrorCode
from sibench_ui.gateway.fake.chip import build_chip


def second_dut(harness, peripherals=None):
    """DUT 2 connected (the whole chip, or only `peripherals`), then back to DUT 1."""
    chip = [p for p in build_chip() if peripherals is None or p.name in peripherals]
    harness.fake.replace_dut(2, peripherals=chip)
    harness.state.set_position(2)
    harness.services.connection.connect(2)
    harness.scheduler.run_pending()
    harness.state.set_position(1)
    harness.scheduler.run_pending()


def test_rerunning_a_field_write_whose_field_this_chip_lacks_writes_nothing(harness):
    """It fell back to writing the field's small value over the whole register."""
    harness.services.history.record(WRITE, "BUFC.LPMODE", 1, field_name="NOSUCHFIELD")
    history = harness.shell.history
    history.select(0, "single")
    history.runSelected()
    assert harness.fake.calls_to("registers.write") == []
    assert harness.fake.calls_to("registers.write_field") == []
    assert "no field NOSUCHFIELD" in harness.ix.toasts[-1][1]


def test_a_memory_write_confirmed_after_switching_dut_is_not_sent(harness):
    second_dut(harness)
    mem = harness.shell.memory
    mem.setField("writeAddress", "0x20000000")
    mem.setField("writeValue", "0x1")
    ask = harness.ix.confirm

    def switch_then_yes(request):
        harness.state.set_position(2)   # the user picks DUT 2 while the confirmation (naming DUT 1) is open
        harness.ix.answer_next(True)
        return ask(request)

    harness.ix.confirm = switch_then_yes
    mem.write()
    harness.scheduler.run_pending()
    assert ("DUT", "1") in harness.ix.confirms[-1].details
    assert harness.fake.calls_to("memory.write") == []


def test_the_open_register_follows_the_dut_switch(harness):
    """The detail kept DUT 1's register definition, so a bit click wrote DUT 1's reset value to DUT 2."""
    second_dut(harness, peripherals=("AGC", "MODEM"))
    harness.select("MODEM.CTRL")
    assert harness.services.catalog.register("MODEM.CTRL") is harness.selection.current
    harness.select("BUFC.LPMODE")
    harness.state.set_position(2)          # DUT 2's chip has no BUFC
    harness.scheduler.run_pending()
    assert harness.selection.current is None
    assert harness.shell.detail.mode == "empty"
    harness.state.set_position(1)          # back on a chip that has it: it opens again
    harness.scheduler.run_pending()
    assert harness.selection.current is harness.services.catalog.register("BUFC.LPMODE")


def test_each_dut_opens_what_it_had_open_with_its_own_chips_definition(harness):
    """Each DUT remembers its open register, like a tab, and never shows another chip's definition of it."""
    second_dut(harness)
    harness.select("MODEM.CTRL")
    on_dut1 = harness.selection.current
    harness.state.set_position(2)
    harness.scheduler.run_pending()
    assert harness.selection.current is None             # DUT 2 had nothing open
    harness.select("MODEM.CTRL")
    on_dut2 = harness.selection.current
    assert on_dut2 is not on_dut1                        # DUT 2's chip's definition
    harness.select("AGC.CTRL0")
    harness.state.set_position(1)
    harness.scheduler.run_pending()
    assert harness.selection.current is harness.services.catalog.register("MODEM.CTRL")
    assert harness.selection.current is not on_dut2
    harness.state.set_position(2)
    harness.scheduler.run_pending()
    assert harness.selection.current is harness.services.catalog.register("AGC.CTRL0")


def test_closing_the_register_isnt_undone_by_a_later_tree(harness):
    harness.select("BUFC.LPMODE")
    harness.selection.select(None)
    harness.state.set_position(3)
    harness.scheduler.run_pending()
    harness.state.set_position(1)
    harness.scheduler.run_pending()
    assert harness.selection.current is None


def test_opening_a_read_sensitive_register_doesnt_read_it(harness):
    """Reading USART0.RXDATA pops its FIFO: looking at its fields mustn't."""
    harness.select("USART0.RXDATA")
    assert harness.fake.calls_to("registers.read") == []
    harness.shell.detail.read()            # the user asking for it still reads it
    assert len(harness.fake.calls_to("registers.read")) == 1


def test_running_actions_doesnt_reread_an_open_read_sensitive_register(harness):
    harness.select("USART0.RXDATA")
    harness.services.actions.run_finished.emit(True)
    assert harness.fake.calls_to("registers.read") == []


def test_the_reread_after_actions_logs_a_failure_without_an_error_message(harness):
    harness.select("BUFC.LPMODE")
    toasts = len(harness.ix.toasts)
    harness.fake.fail_next("registers.read", ErrorCode.HARDWARE_ERROR)
    harness.services.actions.run_finished.emit(True)
    harness.scheduler.run_pending()
    assert harness.fake.calls_to("registers.read")      # it did try
    assert harness.ix.toasts[toasts:] == []


# ---- what a disconnect or a DUT switch does to the watch list and the data logger ----------------------------

def test_a_manual_disconnect_ends_the_watch_and_a_polling_recording(harness):
    """The station ends a DUT's watches on dut.disconnect without sending dut.disconnected, so the watch stayed
    'live' on nothing and the logger kept polling a DUT that wasn't there."""
    harness.services.watch.add("BUFC.LPMODE")
    harness.services.watch.start()
    harness.services.logger.track("MODEM.CTRL")
    harness.services.logger.start(0.05)     # below the watch's 0.1 s minimum: polled
    harness.scheduler.run_pending()
    assert harness.services.watch.live and harness.services.logger.recording
    harness.services.connection.disconnect(1)
    harness.scheduler.run_pending()
    assert not harness.services.watch.live
    assert not harness.services.logger.recording
    assert not harness.shell.recovery.visible   # the user's own disconnect isn't a lost DUT


def test_switching_dut_keeps_the_recorded_samples_as_the_toast_says(harness):
    """The tree reloading for the new DUT rebuilt every series empty, right after 'Your data is kept'."""
    second_dut(harness)
    logger = harness.services.logger
    logger.track("MODEM.CTRL")
    logger.start(0.05)
    harness.scheduler.advance(300)
    count = logger.sample_count
    assert count > 0 and len(logger.series[0].values) == count
    harness.state.set_position(2)
    harness.scheduler.run_pending()
    assert not logger.recording
    assert "MODEM.CTRL" not in logger.saved_names and logger.sample_count == 0   # DUT 2's own logger
    harness.state.set_position(1)
    harness.scheduler.run_pending()
    assert not logger.recording                               # paused by the switch
    assert len(logger.series[0].values) == count and logger.sample_count == count


def test_clearing_the_watch_list_before_the_first_connect_sticks(harness):
    """Before the catalog loaded, Clear only emptied the (still empty) items; the file's names came back."""
    harness.services.watch.add("BUFC.LPMODE")
    h = harness.restart(connect=False)
    h.services.watch.clear()
    h = h.restart(connect=True)
    assert h.services.watch.items == []


def test_reconnecting_a_dut_whose_tree_was_emptied_loads_it_again(harness):
    """Showing DUT 1 while it was down emptied the tree; Reconnect said Connected and left it empty."""
    harness.fake.drop_dut(1)
    harness.scheduler.run_pending()
    harness.state.set_position(2)          # look elsewhere, then back: DUT 1 is down, so its tree empties
    harness.scheduler.run_pending()
    harness.state.set_position(1)
    harness.scheduler.run_pending()
    assert harness.services.catalog.peripherals == []
    harness.services.connection.reconnect(1)
    harness.scheduler.run_pending()
    assert harness.state.facts.dut_connected
    assert harness.services.catalog.register("BUFC.LPMODE") is not None


def test_a_prs_route_answered_after_a_dut_switch_isnt_listed_for_the_new_dut(harness):
    """The route was added to the list the page shows for whichever DUT was selected when the reply came."""
    from sibench_ui.models.station import PrsRoute
    second_dut(harness)
    harness.fake.auto_resolve = False
    harness.services.prs.apply(PrsRoute("FRAMEDET", "PA0", 0))
    harness.state.set_position(2)
    harness.fake.auto_resolve = True
    harness.fake.release()
    harness.scheduler.run_pending()
    assert harness.services.prs.routes == []
    assert harness.fake.calls_to("rf.prs_route")[-1].position == 1


def test_rerunning_history_waits_for_each_write_and_stops_at_a_refused_one(harness):
    """Every selected entry was started at once: the write after a critical one went out before its confirmation
    was answered, and even when the user refused it."""
    history = harness.services.history
    history.record(WRITE, "CMU.CTRL", 1)       # critical: asks first
    history.record(WRITE, "BUFC.LPMODE", 1)
    vm = harness.shell.history
    vm.select(0, "single")
    vm.select(len(vm.model.items) - 1, "range")
    harness.ix.answer_next(False)               # the user refuses the critical write
    vm.runSelected()
    harness.scheduler.run_pending()
    assert "BUFC.LPMODE" not in [c.params.get("name") for c in harness.fake.calls_to("registers.write")]
    assert "Stopped at entry 1 of 2" in harness.ix.toasts[-1][1]


def test_a_watch_write_typed_after_switching_dut_is_not_sent(harness):
    """The prompt didn't keep its DUT: a switch in the top bar while typing sent the write to the other DUT."""
    second_dut(harness)
    watch = harness.services.watch
    watch.clear()
    watch.add("BUFC.LPMODE")
    harness.state.set_position(2)
    harness.scheduler.run_pending()
    watch.add("BUFC.LPMODE")
    harness.state.set_position(1)
    harness.scheduler.run_pending()
    vm = harness.shell.watch
    ask = harness.ix.prompt

    def switch_then_answer(request):
        harness.state.set_position(2)
        harness.scheduler.run_pending()
        harness.ix.answer_next({"value": "1"})
        return ask(request)
    harness.ix.prompt = switch_then_answer
    vm.writeValue(0)
    harness.scheduler.run_pending()
    assert harness.fake.calls_to("registers.write_field") == [] and harness.fake.calls_to("registers.write") == []
    assert "wasn't written" in harness.ix.toasts[-1][1]


def test_history_keeps_the_value_written_not_the_read_back(harness):
    """Found in review #5: it kept the read-back, so replaying a write to a register with read-only bits (or a
    write-1-to-clear flag) wrote something else."""
    reg = harness.select("BUFC.BUF0_CTRL")      # bits 3-7 read as zero
    harness.services.registers.write(reg, 0xFF)
    harness.scheduler.run_pending()
    entry = harness.services.history.entries[-1]
    assert (entry.operation, entry.value, entry.register_value) == (WRITE, 0xFF, 0x07)
