"""Cross-tab behaviour through the real container: connection, disconnect recovery, global state."""

import pytest

from sibench_ui.gateway.errors import ErrorCode


@pytest.mark.req("3.connect")
def test_connecting_from_the_sheet_loads_the_tree_and_enables_reads(disconnected):
    h = disconnected
    assert h.shell.state.connectionText == "Disconnected"
    assert h.shell.tree.model.count == 0
    h.fake.auto_resolve = False
    h.shell.connection.openSheet()
    h.shell.connection.connect()
    assert h.shell.state.connectionText == "Connecting…" and h.shell.connection.busy is True
    h.fake.release()
    h.fake.auto_resolve = True
    h.fake.release()
    assert h.shell.state.connectionText == "Connected"
    assert h.shell.state.chipLabel == "EFR32XG29XFULL · revA0"
    assert h.shell.tree.model.count == 12
    assert any("Connected" in r["text"] for r in h.shell.connection.console.items)


def test_connect_failure_is_shown_and_leaves_the_button_usable(disconnected):
    disconnected.fake.fail_next("dut.connect", ErrorCode.HARDWARE_ERROR, "J-Link not found")
    disconnected.shell.connection.connect()
    assert disconnected.shell.connection.busy is False
    assert disconnected.ix.toasts[-1][0] == "error"


@pytest.mark.req("3.disconnect-recovery")
def test_dut_drop_opens_recovery_disables_writes_and_reconnect_restores(harness):
    harness.select("BUFC.LPMODE")
    assert harness.shell.detail.canWrite is True
    harness.fake.drop_dut(1, "power cycle", "heartbeat")
    recovery = harness.shell.recovery
    assert recovery.visible is True and recovery.cause == "power cycle"
    assert harness.shell.detail.canWrite is False
    assert harness.shell.state.connectionText == "Disconnected"
    recovery.reconnect()
    assert recovery.reconnected is True
    assert harness.shell.detail.canWrite is True
    recovery.loadLpwPhy()  # opens the Radio and PHY page, where the PHY is chosen
    assert recovery.visible is False and harness.shell.currentPage == "radio"
    harness.shell.lpwPhy.load()
    harness.scheduler.run_pending()
    assert harness.shell.state.phyText == "PHY · BLE_1M"
    assert recovery.wifiAvailable is False  # Lion, not Everest


def test_disconnect_during_a_read_is_detected(harness):
    harness.fake.drop_after_reads = 1
    harness.select("BUFC.LPMODE")
    assert harness.shell.recovery.visible is True
    assert harness.shell.recovery.detectedBy == "registers.read"


def test_only_one_recovery_dialog_at_a_time(harness):
    harness.fake.drop_dut(1, "first")
    harness.fake.drop_dut(1, "second")
    assert harness.shell.recovery.cause == "first"


def test_writes_are_blocked_while_a_sequence_runs(harness):
    harness.select("BUFC.LPMODE")
    harness.shell.sequences.run()
    assert harness.shell.detail.canWrite is False
    assert harness.shell.state.activityText == "Activity executing"
    harness.scheduler.run_pending()
    assert harness.shell.detail.canWrite is True


def test_dark_mode_persists_across_restarts(harness):
    harness.shell.state.toggleDarkMode()
    assert harness.shell.state.darkMode is True
    assert harness.restart().shell.state.darkMode is True


def test_navigation_only_accepts_known_pages(harness):
    harness.shell.navigate("watch")
    assert harness.shell.currentPage == "watch"
    harness.shell.navigate("nope")
    assert harness.shell.currentPage == "watch"


def test_demo_data_never_overwrites_existing_settings(harness):
    harness.services.favorites.toggle("GPIO.LOCK")
    names = list(harness.services.favorites.names)
    assert harness.restart().services.favorites.names == names


def test_hello_is_sent_again_when_the_station_comes_up_after_a_failed_start(harness):
    """Found in review: with the station not up yet the startup's hello failed, and nothing asked again, so the
    station's protocol stayed unknown. The first status from the station (it came up) sends hello again."""
    harness.state.protocol = None
    harness.fake.fail_next("sys.hello", ErrorCode.INTERNAL, "Can't reach the station")
    connection = harness.services.connection
    connection._hello_answered = False   # as at startup
    connection.start()
    harness.scheduler.run_pending()
    assert harness.state.protocol is None
    harness.connect_also(2)   # any status change from the station
    assert harness.state.protocol is not None


def test_the_connect_sheet_disconnect_follows_the_sheets_dut_not_the_top_bars(harness):
    """Disconnect was enabled or not by the top bar's DUT, whichever DUT the sheet showed."""
    sheet = harness.shell.connection
    sheet.openSheet()
    sheet.setPosition(2)
    assert sheet.connected is False       # DUT 1 (the top bar's) is connected, DUT 2 isn't
    sheet.setPosition(1)
    assert sheet.connected is True


def test_recovering_a_dut_that_isnt_shown_loads_its_phy_on_it(harness):
    """Load PHY opened the Radio page on the shown DUT, so the PHY went onto another DUT than the one that dropped."""
    harness.connect_also(2)
    harness.state.set_position(1)
    harness.scheduler.run_pending()
    harness.fake.drop_dut(2, "power cycle", "heartbeat")
    recovery = harness.shell.recovery
    assert recovery.position == 2
    recovery.reconnect()
    harness.scheduler.run_pending()
    recovery.loadLpwPhy()
    assert harness.state.position == 2 and harness.shell.currentPage == "radio"


def test_a_dut_connected_without_us_shows_its_chip_and_tree(disconnected):
    """Found in review #5: a DUT connected before SiBench started, or by another client, showed Connected with
    "No chip" and an empty register tree: only our own connect asked for them."""
    h = disconnected
    assert h.state.chip is None and not h.services.catalog.peripherals
    h.fake.connect_dut(1)                       # not through SiBench
    h.scheduler.run_pending()
    assert h.state.chip is not None and h.state.chip.part
    assert h.services.catalog.peripherals and h.services.catalog.position == 1


def test_our_own_connect_loads_the_tree_once(disconnected):
    h = disconnected
    h.services.connection.connect(1)
    h.scheduler.run_pending()
    assert len(h.fake.calls_to("registers.tree")) == 1   # the status event that comes first doesn't load it too


def test_a_reconnect_to_the_station_says_hello_and_sets_the_timeout_again(harness):
    """Found in review #5: after the station restarted, the saved RPC timeout wasn't sent again, so the station
    went back to its default while SiBench showed the saved one."""
    from sibench_ui.models.station import StationReconnected
    hellos = len(harness.fake.calls_to("sys.hello"))
    timeouts = len(harness.fake.calls_to("dut.set_rpc_timeout"))
    harness.fake.events.emit(StationReconnected())
    harness.scheduler.run_pending()
    assert len(harness.fake.calls_to("sys.hello")) == hellos + 1
    assert len(harness.fake.calls_to("dut.set_rpc_timeout")) == timeouts + 1


def test_a_station_on_another_protocol_is_said_up_front(harness, monkeypatch):
    from sibench_ui.gateway.call import Call
    from sibench_ui.models.station import StationReconnected
    monkeypatch.setattr(harness.fake, "hello", lambda *a, **k: Call.succeeded({"release_id": "x", "protocol": 3}))
    harness.fake.events.emit(StationReconnected())
    harness.scheduler.run_pending()
    assert any("protocol 3" in text for _, text in harness.ix.toasts)


def _swap_board_outside_sibench(h):
    """Another client disconnects DUT 1, an Everest board goes in, and it's connected again, all without us."""
    from sibench_ui.models.registers import ChipInfo
    h.fake.drop_dut(1)
    h.scheduler.run_pending()
    h.fake.replace_dut(1, chip=ChipInfo("SIWG917M", "B0", "EVEREST"))
    h.fake.connect_dut(1)
    h.scheduler.run_pending()


def test_a_board_swapped_outside_sibench_shows_the_new_chip(harness):
    """Found in review #6: the previous board's chip was kept, so the title and the WiFi check stayed on it."""
    assert harness.state.chip.part != "SIWG917M"
    _swap_board_outside_sibench(harness)
    assert (harness.state.chip.part, harness.state.chip.family) == ("SIWG917M", "everest")


def test_system_information_follows_a_board_connected_again_in_the_same_position(harness):
    """Found in review #6: it refreshed on a change of position only, so connecting again (another board, same
    position) kept showing the previous board's information."""
    from sibench_ui.models.registers import ChipInfo
    vm = harness.shell.systemInfo
    harness.fake.replace_dut(1, chip=ChipInfo("SIWG917M", "B0", "EVEREST"))
    harness.services.connection.connect(1)
    harness.scheduler.run_pending()
    assert "SIWG917M" in vm.statusText


def test_system_information_answered_after_a_disconnect_isnt_shown(harness):
    """Found in review #6: the late answer filled the tables back in over "not connected"."""
    from sibench_ui.gateway.call import Call
    from sibench_ui.models.station import DutInfo
    vm = harness.shell.systemInfo
    reply: Call = Call()
    harness.fake.dut_info = lambda position: reply   # answered by the station before the disconnect, arriving after
    vm.refresh()
    harness.fake.drop_dut(1)
    harness.scheduler.run_pending()
    reply.resolve(DutInfo("EFR32MG24", "A0"))
    assert vm.sections == [] and not vm.busy


def test_a_failed_connect_the_station_says_connected_still_loads_chip_and_tree(disconnected):
    """Found in review #6: the status saying connected came first and was left to the connect, which then failed
    (a timeout, say), so nothing loaded the DUT's chip or tree."""
    h = disconnected
    original = h.fake.connect_dut

    def connected_but_timed_out(position, *args, **kwargs):
        original(position, *args, **kwargs)
        from sibench_ui.gateway.call import Call
        from sibench_ui.gateway.errors import ApiError
        return Call.failed(ApiError(ErrorCode.TIMEOUT, "No answer in time"))
    h.fake.connect_dut = connected_but_timed_out
    h.services.connection.connect(1)
    h.scheduler.run_pending()
    assert h.state.chip is not None and h.services.catalog.peripherals
