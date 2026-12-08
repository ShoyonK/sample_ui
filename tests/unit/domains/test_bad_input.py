"""What the user types or a file holds that the app couldn't handle: a crash, a stuck page or a broken file
before. Found in the fourth review."""

import datetime as dt
import json

import pytest

from sibench_ui.core.dumps import parse_csv
from sibench_ui.core.dut_control import build_kwargs
from sibench_ui.core.instruments import parse_float
from sibench_ui.stores.formats import read_other_duts
from sibench_ui.stores.schemas import CLEANERS, Report
from station_protocol.framing import encode_frame


@pytest.mark.parametrize("typed", ["{1, 2}", "(1+2j)", "[b'x']", "1e500"])
def test_a_dut_control_value_json_cant_carry_is_a_problem_not_a_crash(typed):
    """These parse as Python literals but can't be sent: the call crashed and left the explorer stuck running."""
    params = [{"name": "x", "required": True, "default_repr": None, "annotation": ""}]
    kwargs, problems = build_kwargs(params, {"x": typed})
    assert kwargs == {} and problems and "can't be sent" in problems[0]


def test_lists_dicts_and_numbers_still_go_through():
    params = [{"name": "x", "required": True, "default_repr": None, "annotation": ""}]
    kwargs, problems = build_kwargs(params, {"x": "[1, 2.5, 'a', None, {'k': True}]"})
    assert problems == [] and kwargs == {"x": [1, 2.5, "a", None, {"k": True}]}


@pytest.mark.parametrize("text", ["inf", "-INF", "nan", "1e500"])
def test_infinite_and_nan_numbers_arent_numbers(text):
    """MODE=INF was kept as a float: the settings file and the wire got Infinity, which isn't JSON."""
    assert parse_float(text) is None


def test_a_frame_with_nan_is_refused_before_it_is_sent():
    with pytest.raises(ValueError):
        encode_frame({"value": float("nan")})


def test_a_dump_whose_stamp_isnt_a_date_still_reads():
    """Eight and six digits that aren't a date and time made the dump unreadable, so it vanished from the list."""
    modified = dt.datetime(2026, 12, 7, 10, 0, 0)
    dump = parse_csv("Peripheral,Register,Address,Value\n", "board_20261399_256199.csv", modified)
    assert dump.name == "board_20261399_256199" and dump.timestamp == modified


@pytest.mark.parametrize("key", ["²", "٣"])
def test_a_dut_number_that_isnt_ascii_digits_is_skipped(key):
    """"²".isdigit() is true but int("²") raises, which crashed reading the file."""
    raw = {"other_duts": {key: ["BUFC.LPMODE"], "2": ["MODEM.CTRL"]}}
    assert read_other_duts(raw) == {2: ["MODEM.CTRL"]}
    report = Report("watch_list.json")
    CLEANERS["watch_list"]({"watched_fields": [], "refresh_rate": 1.0, **raw}, report)
    assert report.problems


@pytest.mark.parametrize("bad", [{"dumps": 5}, {"actions": ["a"]}, {"favorites": 3, "history": {"a": 1}}])
def test_a_session_file_with_parts_of_the_wrong_type_lists_and_previews(harness, bad):
    """The browser lists files before checking them: a number or a list in the wrong place crashed it."""
    folder = harness.services.sessions.directory
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "odd.json").write_text(json.dumps({"session_name": "odd", **bad}), encoding="utf-8")
    vm = harness.shell.sessions
    vm.openBrowser()
    assert "odd" in [r["name"] for r in vm.model.items]
    vm.select(next(i for i, r in enumerate(vm.model.items) if r["name"] == "odd"))
    assert vm.preview


def test_deleting_a_dump_keeps_it_out_of_sessions_saved_afterwards(harness):
    """It stayed in the dumps a session saves, and loading that session wrote its file back."""
    harness.take_dump(["BUFC"], name="gone")
    dumps = harness.services.dumps
    dump = next(d for d in dumps.dumps if d.name == "gone")
    dumps.delete(dumps.directory / dump.file_name)
    assert all(d.name != "gone" for d in harness.services.sessions.snapshot("s")["dumps"])


# ---- found in review #5 --------------------------------------------------------------------------------------

def test_a_saved_dut_control_op_without_name_or_params_still_goes_on_the_wire():
    """They're optional in a saved action, but the station requires both: the run was refused."""
    from sibench_ui.core.ops import KINDS
    op = {"type": "dut_control_method", "method_path": "lpw.radio.SetChannel"}
    assert KINDS["dut_control_method"].wire(op, {}) == {
        "type": "dut_control_method", "method_path": "lpw.radio.SetChannel", "method_name": "SetChannel",
        "params": {}}


def test_a_register_wider_than_32_bits_opens():
    """A field above bit 31 (a 64-bit register from the station's SVD) raised IndexError."""
    from sibench_ui.domains.registers.detail_viewmodel import _field_bits
    from sibench_ui.models.registers import FieldDef, RegisterDef
    reg = RegisterDef("P", "WIDE", 0, width=64, fields=(FieldDef("P.WIDE", "LO", 0, 4), FieldDef("P.WIDE", "HI", 30, 8)))
    covered = _field_bits(reg)
    assert len(covered) == 32 and covered[:4] == [True] * 4 and covered[30:] == [True, True]


@pytest.mark.parametrize("uid, shown", [("0x0123456789ABCDEF", "0x0123456789ABCDEF"), ("", "—"),
                                        ("not a number", "not a number"), (255, "0x00000000000000FF")])
def test_a_unique_id_in_any_form_shows(uid, shown):
    """A hex string raised ValueError, and the System Information page stayed busy for good."""
    from sibench_ui.domains.connection.system_info import sections
    from sibench_ui.models.station import DutInfo
    rows = dict(sections(DutInfo("EFR32", "A0", {"UNIQUE_ID": uid}))[1][1])
    assert rows["Unique ID"] == shown


def test_capture_data_that_isnt_base64_ends_the_download(harness):
    """The download raised, leaving the ECA card busy until restart."""
    from sibench_ui.gateway.call import Call
    from sibench_ui.models.station import CaptureMeta, CapturePage, CaptureSpec
    meta = CaptureMeta(CaptureSpec(("ch1",), "immediate"), 0.0, 4)
    harness.fake.eca_result = lambda *_: Call.succeeded(CapturePage(meta, 0, 4, {"ch1": "abc"}, False))
    eca = harness.container.services.eca
    eca._download("bad")
    assert not eca.busy and "can't be read" in eca.progress_text


def test_a_capture_with_a_short_channel_saves():
    """sample_count said more than a channel had: IndexError out of Save CSV."""
    from sibench_ui.core.eca import to_csv
    from sibench_ui.models.instruments import Capture
    from sibench_ui.models.station import CaptureMeta, CaptureSpec
    meta = CaptureMeta(CaptureSpec(("a", "b"), "immediate"), 0.0, 3)
    lines = to_csv(Capture(meta, {"a": [1, 2, 3], "b": [4, 5]})).splitlines()
    assert lines[-2:] == ["0,1,4", "1e-06,2,5"]


def test_a_dump_that_cant_be_deleted_says_so(harness, monkeypatch):
    """Open in Excel, the CSV is locked: the error escaped the confirm's answer, and the queued confirms stopped."""
    harness.take_dump(["BUFC"], name="locked")
    dumps = harness.services.dumps

    def locked(path):
        raise PermissionError(13, "The file is in use")
    monkeypatch.setattr(dumps, "delete", locked)
    vm = harness.shell.dumps
    vm.refresh()
    vm.select(next(i for i, f in enumerate(vm._files) if f.path.stem.startswith("locked")))
    harness.ix.answer_next(True)
    vm.deleteSelected()
    assert "Couldn't delete dump locked" in harness.ix.toasts[-1][1]


def test_a_confirm_whose_answer_raises_still_shows_the_next(qapp):
    from sibench_ui.models.dialogs import ConfirmRequest
    from sibench_ui.shared.dialogs import DialogsViewModel
    dialogs = DialogsViewModel()

    def boom(_):
        raise RuntimeError("a bug in the answer's callback")
    dialogs.confirm_request(ConfirmRequest("A", "")).then(boom)
    dialogs.confirm_request(ConfirmRequest("B", ""))
    with pytest.raises(RuntimeError):
        dialogs.answerConfirm(True, False)
    assert dialogs.confirm["title"] == "B"


# ---- found in review #6 --------------------------------------------------------------------------------------

@pytest.mark.parametrize("stamp", ["2026-12-07T10:00:00Z", "2026-12-07T10:00:00z", "2026-12-07T10:00:00+00:00"])
def test_a_dump_stamped_in_utc_restores(stamp):
    """Python 3.10's fromisoformat refuses a trailing Z, and the session's dump was dropped."""
    from sibench_ui.models.dumps import RegisterDump
    dump = RegisterDump.from_dict({"name": "d", "timestamp": stamp, "values": {"BUFC.LPMODE": "0x1"}})
    assert dump.timestamp.utcoffset() == dt.timedelta(0)


def test_an_action_value_too_big_for_the_file_is_refused_while_disconnected(disconnected):
    """With no DUT the register isn't known: 0x123456789 saved, then the whole action was dropped next launch."""
    names = [r["name"] for r in disconnected.shell.actions.model.items]
    disconnected.shell.actions.select(names.index("ble_1m_rx_setup"))
    disconnected.shell.actions.editCurrent()
    editor = disconnected.shell.actionEditor
    editor.setEditValue(2, "0x123456789")
    editor.saveEdit()
    assert "out of range" in disconnected.ix.toasts[-1][1]
    assert disconnected.restart().services.actions.get("ble_1m_rx_setup") is not None


def test_test_results_with_null_fields_end_the_run(harness):
    """A station sending null for notes or output raised, and the Tests page stayed Running for good."""
    from test_run_starts import finishing_before_its_reply
    tests = harness.services.station_tests
    tests.load()
    harness.scheduler.run_pending()
    first = tests.tests[0].id
    results = [{"id": first, "passed": False, "started": None, "duration_s": None, "notes": None, "output": None}]
    finishing_before_its_reply(harness, "run_tests", ok=True, results=results)
    tests.start([first])
    harness.scheduler.run_pending()
    assert not tests.run.running and tests.run.summary() == "0 passed, 1 failed"


def test_deleting_a_session_not_listed_leaves_the_file_its_name_would_make(harness):
    """"A/B" and "A_B" make the same file name: deleting "A/B", not listed, deleted A_B's file."""
    sessions = harness.services.sessions
    sessions.save("A_B")
    sessions.list()
    sessions.delete("A/B")
    assert sessions.preview("A/B") == {}
    assert sessions.preview("A_B")


def test_a_settings_file_that_couldnt_be_written_isnt_counted_as_imported(harness, tmp_path, monkeypatch):
    bundle = tmp_path / "bundle.json"
    transfer = harness.services.transfer
    transfer.export(bundle)
    monkeypatch.setattr(transfer._stores["favorites"], "save", lambda data: False)
    imported, _ = transfer.import_(bundle)
    assert "favorites" not in imported and "actions" in imported
