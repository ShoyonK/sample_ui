"""Each DUT is its own workspace, like a browser tab (its watch list, logger, open register, last memory read and
PRS routes), and each connection of a DUT is its own session: nothing confirmed for one connection goes to the
next one at the same position."""

import json

from sibench_ui.gateway.fake.chip import build_chip
from sibench_ui.models.station import PrsRoute
from sibench_ui.stores.json_store import JsonStore
from sibench_ui.stores.schemas import CLEANERS


def run(harness):
    harness.scheduler.run_pending()


def second_dut(harness):
    """DUT 2 connected (the same chip), then back to DUT 1."""
    harness.fake.replace_dut(2)
    harness.state.set_position(2)
    harness.services.connection.connect(2)
    run(harness)
    harness.state.set_position(1)
    run(harness)


def swap_board(harness, position, without=()):
    """Another board on that DUT: disconnected, replaced (lacking the `without` peripherals), connected again."""
    harness.services.connection.disconnect(position)
    run(harness)
    harness.fake.replace_dut(position, peripherals=[p for p in build_chip() if p.name not in without])
    harness.services.connection.connect(position)
    run(harness)


def reconnect(harness, position=1):
    harness.fake.drop_dut(position)
    run(harness)
    harness.services.connection.reconnect(position)
    run(harness)


# ---- sessions --------------------------------------------------------------------------------------------

def test_each_connection_of_a_dut_is_a_new_session(harness):
    first = harness.state.session
    assert first is not None and first.active
    reconnect(harness)
    assert not first.active
    assert harness.state.session is not None and harness.state.session.epoch == first.epoch + 1


def test_a_critical_write_confirmed_after_its_dut_reconnected_is_not_sent(harness):
    """Comparing positions let it through: the confirmation was for the connection before (maybe another board)."""
    reg = harness.register("CMU.CTRL")
    ask = harness.ix.confirm

    def reconnect_then_yes(request):
        reconnect(harness)
        harness.ix.answer_next(True)
        return ask(request)

    harness.ix.confirm = reconnect_then_yes
    harness.services.registers.write(reg, 1)
    run(harness)
    assert len(harness.fake.calls_to("registers.write")) == 1   # only the first, unconfirmed attempt


def test_a_memory_write_confirmed_after_its_dut_reconnected_is_not_sent(harness):
    mem = harness.shell.memory
    mem.setField("writeAddress", "0x20000000")
    mem.setField("writeValue", "0x1")
    ask = harness.ix.confirm

    def reconnect_then_yes(request):
        reconnect(harness)
        harness.ix.answer_next(True)
        return ask(request)

    harness.ix.confirm = reconnect_then_yes
    mem.write()
    run(harness)
    assert harness.fake.calls_to("memory.write") == []
    assert "reconnected" in harness.ix.toasts[-1][1]


# ---- watch list and data logger --------------------------------------------------------------------------

def test_each_dut_has_its_own_watch_list_saved_apart(harness):
    second_dut(harness)
    watch = harness.services.watch
    watch.add("BUFC.LPMODE")
    dut1 = list(watch.saved_names)
    harness.state.set_position(2)
    run(harness)
    assert "BUFC.LPMODE" not in watch.saved_names   # DUT 2's own list (the demo's)
    watch.clear()
    watch.add("MODEM.CTRL")
    harness.state.set_position(1)
    run(harness)
    assert watch.saved_names == dut1
    saved = json.loads((harness.home / ".sibench" / "watch_list.json").read_text(encoding="utf-8"))
    assert saved["watched_fields"] == dut1 and saved["other_duts"]["2"] == ["MODEM.CTRL"]
    h = harness.restart()
    h.state.set_position(2)
    assert h.services.watch.saved_names == ["MODEM.CTRL"]   # read back, before DUT 2 is even connected


def test_a_smaller_chip_on_dut_2_leaves_dut_1s_lists_alone(harness):
    """The bug that started this: one shared list was resolved against DUT 2's chip and saved without the names
    it lacked, so they were gone from DUT 1 too."""
    harness.services.watch.add("BUFC.LPMODE")
    harness.services.logger.track("BUFC.LPMODE")
    harness.fake.replace_dut(2, peripherals=[p for p in build_chip() if p.name != "BUFC"])
    harness.state.set_position(2)
    harness.services.connection.connect(2)
    run(harness)
    harness.state.set_position(1)
    run(harness)
    assert "BUFC.LPMODE" in [i.name for i in harness.services.watch.items]
    assert "BUFC.LPMODE" in [s.name for s in harness.services.logger.series]


def test_a_board_without_a_watched_register_keeps_it_as_unavailable(harness):
    watch = harness.services.watch
    watch.add("BUFC.LPMODE")
    swap_board(harness, 1, without=("BUFC",))
    assert "BUFC.LPMODE" in watch.missing and "BUFC.LPMODE" in watch.saved_names
    assert all(name.startswith("BUFC.") for name in watch.missing)
    row = next(r for r in harness.shell.watch.model.items if r["name"] == "BUFC.LPMODE")
    assert (row["available"], row["valueText"], row["writable"]) == (False, "Not on this chip", False)
    saved = json.loads((harness.home / ".sibench" / "watch_list.json").read_text(encoding="utf-8"))
    assert "BUFC.LPMODE" in saved["watched_fields"]
    harness.shell.watch.remove(harness.shell.watch.model.items.index(row))   # it can still be removed
    assert "BUFC.LPMODE" not in watch.saved_names


def test_logged_samples_of_a_field_the_board_lacks_come_back_with_a_board_that_has_it(harness):
    logger = harness.services.logger
    logger.track("BUFC.LPMODE")
    logger.start(0.05)
    harness.scheduler.advance(300)
    logger.stop()
    recorded = list(logger.series[-1].values)
    assert recorded
    swap_board(harness, 1, without=("BUFC",))
    assert logger.missing == ["BUFC.LPMODE"]
    row = next(r for r in harness.shell.logger.series.items if r["name"] == "BUFC.LPMODE")
    assert row["available"] is False
    swap_board(harness, 1)
    assert next(s for s in logger.series if s.name == "BUFC.LPMODE").values == recorded


def test_the_per_dut_lists_survive_the_files_validation(tmp_path):
    path = tmp_path / "watch_list.json"
    path.write_text(json.dumps({"watched_fields": ["A.B"], "refresh_rate": 1.0,
                                "other_duts": {"2": ["C.D"], "x": ["E.F"]}}), encoding="utf-8")
    store = JsonStore(path, {}, CLEANERS["watch_list"])
    assert store.load()["other_duts"] == {"2": ["C.D"]}
    assert len(store.problems) == 1   # the position that isn't one


# ---- memory and PRS --------------------------------------------------------------------------------------

def test_each_dut_keeps_its_last_memory_read_until_it_reconnects(harness):
    second_dut(harness)
    memory = harness.services.memory
    memory.read(0x20000000, 16)
    run(harness)
    dut1 = memory.block
    assert dut1 is not None
    harness.state.set_position(2)
    run(harness)
    assert memory.block is None             # DUT 2's viewer: nothing read there yet
    harness.state.set_position(1)
    run(harness)
    assert memory.block == dut1
    reconnect(harness)
    assert memory.block is None             # the memory may be another board's now


def test_prs_routes_stay_listed_across_a_dut_switch_and_go_with_a_disconnect(harness):
    second_dut(harness)
    prs = harness.services.prs
    prs.apply(PrsRoute("FRAMEDET", "PA0", 0))
    run(harness)
    harness.state.set_position(2)
    run(harness)
    assert prs.routes == []
    harness.state.set_position(1)
    run(harness)
    assert prs.routes == [PrsRoute("FRAMEDET", "PA0", 0)]   # still routed on DUT 1's hardware
    harness.services.connection.disconnect(1)
    run(harness)
    harness.services.connection.connect(1)
    run(harness)
    assert prs.routes == []


# ---- found reviewing this change -------------------------------------------------------------------------

def connect_again(harness, position=1):
    """Connect pressed while the DUT is still connected (allowed: dut.connect only requires no_fault)."""
    harness.services.connection.connect(position)
    run(harness)


def test_connecting_a_connected_dut_again_is_a_new_session(harness):
    """It kept the old session, so the old board's confirmations, memory read and routes carried over."""
    first = harness.state.session
    harness.services.memory.read(0x20000000, 16)
    harness.services.prs.apply(PrsRoute("FRAMEDET", "PA0", 0))
    run(harness)
    connect_again(harness)
    assert not first.active and harness.state.session.epoch == first.epoch + 1
    assert harness.services.memory.block is None and harness.services.prs.routes == []


def test_connecting_again_unwatches_what_the_old_connection_watched(harness):
    watch = harness.services.watch
    watch.start()
    run(harness)
    assert watch.live
    connect_again(harness)
    assert not watch.live and harness.fake.calls_to("registers.unwatch")


def test_a_disconnect_seen_only_in_a_status_stops_the_logger(harness):
    """Another client's disconnect, or a dut.disconnected lost in a gap, shows only in sys.status: polling went
    on reading a DUT that was gone."""
    logger = harness.services.logger
    logger.start(0.05)
    harness.scheduler.advance(100)
    harness.fake.facts[1].dut_connected = False
    harness.services.connection.refresh_status()
    run(harness)
    assert not logger.recording
    reads = len(harness.fake.calls_to("registers.read_many"))
    harness.scheduler.advance(500)
    assert len(harness.fake.calls_to("registers.read_many")) == reads


def test_a_register_read_answered_after_a_new_connection_isnt_kept(harness):
    reg = harness.register("BUFC.LPMODE")
    harness.fake.auto_resolve = False
    call = harness.services.registers.read(reg)
    harness.state.set_chip(1, harness.state.chip, harness.state.session)   # the connect reply of a new connection lands first
    harness.fake.auto_resolve = True
    harness.fake.release()
    run(harness)
    assert call.error is not None and "reconnected" in call.error.message
    assert harness.services.registers.cached("BUFC.LPMODE") is None


def test_a_watch_refresh_answered_after_a_new_connection_isnt_shown(harness):
    watch = harness.services.watch
    watch.clear()
    watch.add("BUFC.LPMODE")
    harness.fake.auto_resolve = False
    watch.refresh_once()
    harness.state.set_chip(1, harness.state.chip, harness.state.session)
    harness.fake.auto_resolve = True
    harness.fake.release()
    run(harness)
    assert watch.items[0].value is None


def test_a_list_of_names_the_chip_lacks_starts_no_watch(harness):
    watch, logger = harness.services.watch, harness.services.logger
    watch.clear()
    watch.add("BUFC.LPMODE")
    logger.track("BUFC.LPMODE")
    for name in list(logger.saved_names):
        if name != "BUFC.LPMODE":
            logger.untrack(name)
    swap_board(harness, 1, without=("BUFC",))
    watches = len(harness.fake.calls_to("registers.watch"))
    watch.start()
    logger.start(0.5)
    run(harness)
    assert len(harness.fake.calls_to("registers.watch")) == watches
    assert not watch.live and not logger.recording


def test_a_fresh_connect_is_one_session_whichever_of_reply_and_status_comes_first(harness):
    """The station's status event (DUT connected) comes before the dut.connect reply here, as the API allows: the
    reply ended the session that event began, so every connect began two sessions and cut the first one short."""
    started, ended = [], []
    harness.state.session_started.connect(started.append)
    harness.state.session_ended.connect(ended.append)
    harness.fake.replace_dut(2)
    harness.services.connection.connect(2)
    run(harness)
    assert len(started) == 1 and ended == []
    assert harness.state.session_for(2) is started[0] and started[0].active


def test_connecting_a_connected_dut_through_the_service_ends_its_old_session(harness):
    first = harness.state.session
    harness.services.connection.connect(1)
    run(harness)
    assert not first.active
    assert harness.state.session is not None and harness.state.session.epoch == first.epoch + 1


def test_connecting_again_ends_the_python_session_and_the_api_tree(harness):
    """Another board connected over a connected DUT keeps it connected, so nothing that only watched for a
    disconnect noticed: the console kept the old connection's variables and the explorer the old board's API."""
    session, control = harness.services.session, harness.services.dut_control
    session.ensure()
    control.load()
    run(harness)
    assert session.session_id and control.tree is not None
    old = session.session_id
    harness.services.connection.connect(1)
    run(harness)
    assert session.session_id == "" and control.tree is None
    assert any(c.params.get("session_id") == old for c in harness.fake.calls_to("advanced.console.close"))


def test_a_session_retry_after_a_dut_switch_isnt_run_on_the_other_dut(harness):
    """The retry opened a session on the DUT now shown and sent its id with the first DUT's position."""
    from sibench_ui.gateway.errors import ErrorCode
    harness.connect_also(2)
    session = harness.services.session
    session.ensure()
    run(harness)
    harness.fake.fail_next("advanced.custom_function", ErrorCode.NOT_FOUND, "no such session", {"session_id": "x"})
    harness.fake.auto_resolve = False
    calls = []
    out = session.with_session(lambda sid: calls.append(sid) or harness.fake.custom_function(1, "f", "1", sid))
    harness.state.set_position(2)
    harness.fake.auto_resolve = True
    harness.fake.release()
    run(harness)
    assert out.error is not None and "Switched away from DUT 1" in out.error.message
    assert len(calls) == 1


def test_a_failed_prs_signal_load_isnt_asked_again_on_every_status(harness):
    """Each state change (every status event) sent rf.prs_signals again after one failed, and logged a warning."""
    from sibench_ui.gateway.errors import ErrorCode
    harness.services.connection.disconnect(1)
    run(harness)
    for _ in range(10):   # a station that can't give the list, however often it's asked
        harness.fake.fail_next("rf.prs_signals", ErrorCode.INTERNAL, "no list")
    before = len(harness.fake.calls_to("rf.prs_signals"))   # the harness's own connect asked once
    harness.services.connection.connect(1)
    run(harness)
    for _ in range(3):
        harness.services.connection.refresh_status()
        run(harness)
    assert len(harness.fake.calls_to("rf.prs_signals")) - before == 1
