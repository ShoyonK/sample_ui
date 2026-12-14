"""The Diagnostics page (H-DIAG-1..4): the snapshot and its allowlist, export and copy, the firmware and its
refresh, and the modules a run imported."""

from __future__ import annotations

import json

import pytest

from dh_support import PMON, RUN_MS, SESSION_OPEN_MS, DebugHarness
from debug_harness.core.diagnostics import SCHEMA
from debug_harness.gateway.fake.station import FIRMWARE_STEPS, SETUP_MS

GP_SUITE = r"C:\bench\workspaces\six_rf_workspace\tests\series_six\gp_test_suite"


@pytest.fixture
def dh(tmp_path) -> DebugHarness:
    return DebugHarness(tmp_path)


def _rows(dh: DebugHarness):
    rows = [dh.diagnostics.rows.get(i) for i in range(dh.diagnostics.rows.rowCount())]
    sections, current = {}, None
    for row in rows:
        if row["kind"] == "section":
            current = sections.setdefault(row["label"], {})
        elif row["kind"] == "row":
            current[row["label"]] = row["value"]
        else:
            current["(note)"] = row["label"]
    return sections


def _run(dh: DebugHarness) -> None:
    dh.choose(PMON)
    dh.tests.runTest()
    dh.run.start()
    dh.advance(RUN_MS)


def test_without_a_session_the_snapshot_marks_what_only_a_session_has(dh):
    dh.configure()
    dh.diagnostics.take()
    sections = _rows(dh)
    assert dh.diagnostics.hasSnapshot and dh.diagnostics.takenText.startswith("Taken at ")
    assert sections["Configuration"]["Source"] == "Setup (not in use yet)"
    assert sections["Workspace"]["Instances"] == "10"
    for title in ("DUT", "Instruments", "Firmware"):
        assert sections[title] == {"(note)": "Not available: no session is open"}
    assert sections["Session"] == {"(note)": "No session is open"}


def test_with_a_session_the_snapshot_has_the_dut_instruments_and_firmware(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.diagnostics.take()
    sections = _rows(dh)
    assert sections["Configuration"]["Source"] == "The open session's"
    assert sections["DUT"]["Part number"] == "EFR32MG24B220F1536IM48"
    assert sections["DUT"]["Serial number"] == "Not used by this session"
    assert sections["Instruments"]["power_supply"] == "Keysight E36313A at TCPIP0::10.20.0.21::INSTR"
    assert sections["Session"]["Framework session"] == "open"
    assert sections["Current sequence and instance"]["Instance"] == PMON
    assert len(sections["Firmware"]["Fingerprint (SHA-256)"]) == 64


def test_the_credential_is_shared_by_name_only(dh):
    dh.configure()
    dh.setup.setFlag("db.enabled", True)
    dh.setup.setText("db.queue", "bench-results")
    dh.setup.setText("db.credential_name", "results-writer")
    dh.diagnostics.take()
    assert _rows(dh)["Configuration"]["Results database"] == "On: queue bench-results, credential results-writer"


def test_export_writes_json_with_the_time_and_schema_and_text_otherwise(dh, tmp_path):
    dh.configure()
    dh.diagnostics.take()
    dh.diagnostics.chooser = lambda *_: str(tmp_path / "snap.json")
    dh.diagnostics.export()
    data = json.loads((tmp_path / "snap.json").read_text(encoding="utf-8"))
    assert data["schema"] == SCHEMA and data["taken"]
    dut = next(s for s in data["sections"] if s["title"] == "DUT")
    assert dut == {"title": "DUT", "available": False, "note": "Not available: no session is open", "fields": {}}
    assert dh.shell.statusMessage == f"Saved the snapshot to {tmp_path / 'snap.json'}"
    dh.diagnostics.chooser = lambda *_: str(tmp_path / "snap.txt")
    dh.diagnostics.export()
    text = (tmp_path / "snap.txt").read_text(encoding="utf-8")
    assert text.startswith("Debug Harness snapshot") and "--- Workspace ---" in text


def test_export_cancelled_writes_nothing(dh, tmp_path):
    dh.configure()
    dh.diagnostics.take()
    dh.diagnostics.chooser = lambda *_: None
    dh.diagnostics.export()
    assert list(tmp_path.glob("*.json")) == []


def test_a_failed_export_says_why(dh, tmp_path):
    dh.configure()
    dh.diagnostics.take()
    dh.diagnostics.chooser = lambda *_: str(tmp_path / "no such folder" / "snap.json")
    dh.diagnostics.export()
    assert dh.shell.statusMessage.startswith("Couldn't save snap.json")


def test_firmware_shows_once_a_session_opens_and_changes_between_runs(dh):
    assert dh.diagnostics.firmwareNote == "Not available: no session is open"
    dh.open_session()
    assert dh.diagnostics.firmwareNote == "" and dh.diagnostics.firmwareRows[0]["value"] == "EFR32xG24"
    assert dh.diagnostics.firmwareStatus == "Unchanged since the session loaded it"
    dh.fake.change_firmware(1, r"bindings\rail_lib.py")
    _run(dh)
    assert dh.diagnostics.changedFiles == [r"bindings\rail_lib.py"]
    assert dh.diagnostics.firmwareStatus.startswith("1 file changed")


def test_refresh_firmware_stays_on_the_page_and_reloads(dh):
    dh.open_session()
    dh.fake.change_firmware(1, r"bindings\rail_lib.py")
    dh.container.diagnostics.check_firmware()
    dh.shell.navigate("diagnostics")
    assert dh.diagnostics.canRefresh and dh.diagnostics.target == "LAB-FAKE-01 · position 1 · EFR32"
    dh.diagnostics.refreshFirmware()
    assert dh.shell.page == "diagnostics" and dh.diagnostics.refreshing and not dh.diagnostics.canRefresh
    assert dh.diagnostics.refreshMessage == FIRMWARE_STEPS[0]
    dh.advance(SETUP_MS * (len(FIRMWARE_STEPS) + 1))
    assert not dh.diagnostics.refreshing and dh.diagnostics.changedFiles == []
    assert dh.shell.statusMessage == "Refreshing the firmware: Firmware refreshed"


def test_refresh_needs_an_open_idle_session(dh):
    dh.configure()
    assert not dh.diagnostics.canRefresh and dh.diagnostics.refreshWhy == "Needs an open session"
    dh.shell.openSession()
    dh.advance(SETUP_MS)
    assert not dh.diagnostics.canRefresh
    dh.advance(SESSION_OPEN_MS)
    assert dh.diagnostics.canRefresh


def test_modules_of_the_last_run_say_which_are_in_the_reload_folders(dh):
    dh.configure()
    dh.setup.setText("reload_dirs", GP_SUITE + "\\")
    assert dh.diagnostics.modulesNote == "No run yet: run a test to see what its code imports"
    dh.open_session()
    _run(dh)
    modules = [dh.diagnostics.modules.get(i) for i in range(dh.diagnostics.modules.rowCount())]
    assert [m["inReload"] for m in modules] == [True, False, False]
    assert modules[0]["name"] == "tests.series_six.gp_test_suite.gp_pmon_test"
    assert dh.diagnostics.modulesTitle == "Imported by Run of GpPmonTest"
    assert dh.diagnostics.modulesSummary == "3 modules, 1 in the reload folders"


def test_reload_folders_are_checked_on_setup(dh):
    dh.configure()
    dh.setup.setText("reload_dirs", r"C:\a; c:\A ;C:\b")
    assert dh.setup.errors["reload_dirs"] == r"Each folder once: C:\a, c:\A is listed twice"
    dh.setup.setText("reload_dirs", r"C:\a;;C:\b; ")
    assert "reload_dirs" not in dh.setup.errors
    assert dh.container.config.config.reload_dirs == (r"C:\a", r"C:\b")


def test_a_snapshot_and_the_firmware_card_agree(dh):
    dh.open_session()
    dh.fake.change_firmware(1, r"bindings\rail_lib.py")
    dh.diagnostics.take()
    assert dh.diagnostics.changedFiles == [r"bindings\rail_lib.py"]


def test_the_modules_of_a_new_run_dont_show_the_last_runs_meanwhile(dh):
    dh.open_session()
    _run(dh)
    service = dh.container.diagnostics
    assert service.modules
    service._port = SlowModules(service._port)
    _run(dh)
    assert service.modules == () and dh.diagnostics.modulesNote == "Reading the modules…"


class Pending:
    """A call the station hasn't answered."""

    def then(self, *_):
        return self


class SlowModules:
    """The station, except that it doesn't answer for the modules yet."""

    def __init__(self, port):
        self._port = port

    def modules(self, _activity_id):
        return Pending()

    def __getattr__(self, name):
        return getattr(self._port, name)


def test_a_firmware_check_answered_after_a_snapshot_doesnt_replace_it(dh):
    dh.open_session()
    service = dh.container.diagnostics
    checks = Holding(service._port, "firmware")
    service._port = checks
    service.check_firmware()                      # answered with the firmware as it is now, but held back
    dh.fake.change_firmware(1, r"bindings\rail_lib.py")
    dh.diagnostics.take()
    assert dh.diagnostics.changedFiles == [r"bindings\rail_lib.py"]
    checks.held[0].release()
    assert dh.diagnostics.changedFiles == [r"bindings\rail_lib.py"]


class Held:
    """A call the station has answered, held back until release()."""

    def __init__(self, call):
        self._call, self._callbacks = call, (None, None)

    def then(self, on_ok=None, on_err=None):
        self._callbacks = (on_ok, on_err)
        return self

    def release(self):
        self._call.then(*self._callbacks)


class Holding:
    """A port whose `name` answers are held back; everything else is the port's."""

    def __init__(self, port, name):
        self._port, self._name, self.held = port, name, []

    def __getattr__(self, attr):
        method = getattr(self._port, attr)
        if attr != self._name:
            return method

        def held(*args):
            call = Held(method(*args))
            self.held.append(call)
            return call
        return held
