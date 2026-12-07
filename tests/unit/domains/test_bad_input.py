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
