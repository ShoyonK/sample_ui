"""Answers that arrive after the user moved on: a DUT switch, a stop, or a restart while a request was out."""

from sibench_ui.gateway.fake.chip import build_chip


def second_dut(harness):
    """DUT 2 with the same chip as DUT 1, connected; then back to DUT 1."""
    harness.fake.replace_dut(2, peripherals=build_chip())
    harness.state.set_position(2)
    harness.services.connection.connect(2)
    harness.scheduler.run_pending()
    harness.state.set_position(1)
    harness.scheduler.run_pending()


def test_a_critical_write_confirmed_after_switching_dut_is_not_sent(harness):
    second_dut(harness)
    harness.select("CMU.CLKEN0")
    ask = harness.ix.confirm

    def switch_then_yes(request):
        harness.state.set_position(2)   # the user picks DUT 2 while the confirmation is open
        harness.ix.answer_next(True)
        return ask(request)

    harness.ix.confirm = switch_then_yes
    harness.shell.detail.write("0xF0F")
    confirmed = [c for c in harness.fake.calls_to("registers.write") if c.params.get("confirm")]
    assert confirmed == []


def test_a_write_that_finishes_after_a_dut_switch_is_not_shown_as_the_new_duts(harness):
    second_dut(harness)
    reg = harness.select("BUFC.LPMODE")
    harness.fake.auto_resolve = False
    harness.services.registers.write(reg, 0x3)
    harness.state.set_position(2)
    harness.fake.release()
    assert all(e.operation != "WRITE" for e in harness.services.history.entries)


def test_removing_several_watched_rows_while_restarting_keeps_the_watch_live(harness):
    watch = harness.services.watch
    for name in ("BUFC.LPMODE", "CMU.CLKEN0", "BUFC.BUF0_CMD"):
        watch.add(name)
    watch.start(1.0)
    harness.fake.auto_resolve = False
    watch.remove("BUFC.LPMODE")     # restarts the watch: the new start is out
    assert watch.live
    watch.remove("CMU.CLKEN0")      # restarts it again rather than seeing it stopped
    harness.fake.release()
    harness.fake.release()
    assert watch.live
    assert len(harness.fake.fake_registers.watches) == 1   # the superseded start was unwatched


def test_a_watch_stopped_while_starting_does_not_come_back(harness):
    watch = harness.services.watch
    watch.add("BUFC.LPMODE")
    harness.fake.auto_resolve = False
    watch.start(1.0)
    watch.stop()
    harness.fake.release()
    harness.fake.release()
    assert not watch.live
    assert harness.fake.fake_registers.watches == {}


def test_running_no_actions_sends_nothing(harness):
    harness.services.actions.run([])
    assert harness.fake.calls_to("automation.seq.run") == []
    assert harness.services.actions.running is False


def test_a_python_session_opened_for_the_old_dut_is_closed_not_adopted(harness):
    second_dut(harness)
    session = harness.services.session
    harness.fake.auto_resolve = False
    first = session.ensure()
    harness.state.set_position(2)
    second = session.ensure()          # not the open still going for DUT 1
    assert second is not first
    harness.fake.release()
    assert first.error is not None
    assert session.position == 2


def test_a_python_session_still_opening_when_you_switch_dut_is_not_adopted(harness):
    second_dut(harness)
    session = harness.services.session
    harness.fake.auto_resolve = False
    first = session.ensure()
    harness.state.set_position(2)      # nothing runs on DUT 2 before the open answers
    harness.fake.release()
    assert first.error is not None
    assert not session.open
    assert harness.fake.calls_to("advanced.console.close") != []


def test_prs_signals_that_arrive_after_a_dut_switch_land_on_their_own_dut(harness):
    """Each DUT keeps its own signals (loaded once per connection); a late reply never replaces another DUT's."""
    harness.fake.replace_dut(2)
    harness.services.connection.connect(2)   # DUT 2 connected while DUT 1 is shown: its signals aren't loaded yet
    harness.scheduler.run_pending()
    prs = harness.services.prs
    dut1 = prs.catalog
    assert dut1 is not None
    harness.fake.auto_resolve = False
    harness.state.set_position(2)      # DUT 2's tree and signals are requested
    harness.state.set_position(1)      # DUT 1's are already here: nothing is asked for
    harness.fake.auto_resolve = True
    harness.fake.release()             # DUT 2's arrive while DUT 1 is shown
    assert prs.catalog is dut1
    harness.state.set_position(2)
    harness.scheduler.run_pending()
    assert prs.catalog is not None and prs.catalog is not dut1
