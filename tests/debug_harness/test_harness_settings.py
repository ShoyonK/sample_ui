"""The Settings page: the station's address, kept in the preferences; theme and text size."""

from __future__ import annotations

import json

import pytest

from dh_support import DebugHarness
from debug_harness.state.preferences import Preferences
from station_protocol.framing import DEFAULT_PORT


@pytest.fixture
def dh(tmp_path) -> DebugHarness:
    return DebugHarness(tmp_path)


def test_the_address_starts_at_the_default_and_says_it_isnt_used_on_the_demo(dh):
    assert dh.settings.host == "127.0.0.1" and dh.settings.port == str(DEFAULT_PORT)
    assert not dh.settings.canSave
    assert "demo station" in dh.settings.addressNote


def test_a_new_address_is_checked_saved_and_kept(dh, tmp_path):
    dh.settings.setHost("")
    assert dh.settings.hostError == "Enter the station's host name or IP address" and not dh.settings.canSave
    dh.settings.setHost("bench-07:47800")
    assert dh.settings.hostError == "A host name or IP address, without a port or spaces"
    dh.settings.setHost("  bench-07.lab  ")
    dh.settings.setPort("70000")
    assert dh.settings.portError == "A port is 1 to 65535"
    dh.settings.setPort("47801")
    assert dh.settings.canSave and dh.settings.edited
    dh.settings.save()
    assert dh.settings.host == "bench-07.lab" and not dh.settings.edited
    assert dh.shell.statusMessage.startswith("Saved the station address bench-07.lab:47801")
    again = DebugHarness(tmp_path)
    assert again.settings.host == "bench-07.lab" and again.settings.port == "47801"


def test_revert_and_defaults(dh):
    dh.settings.setHost("bench-07")
    dh.settings.revert()
    assert dh.settings.host == "127.0.0.1" and not dh.settings.edited
    dh.settings.setPort("1")
    dh.settings.save()
    dh.settings.useDefaults()
    assert dh.settings.port == str(DEFAULT_PORT) and dh.settings.canSave


@pytest.mark.parametrize("data", [{"station_host": 5}, {"station_host": "a b"}, {"station_port": "47800"},
                                  {"station_port": 0}, {"station_port": True}])
def test_a_bad_saved_address_falls_back_to_the_default(data):
    prefs = Preferences.from_dict(json.loads(json.dumps(data)))
    assert (prefs.station_host, prefs.station_port) == ("127.0.0.1", DEFAULT_PORT)


@pytest.mark.parametrize("host, saved", [("::1", "::1"), ("[::1]", "::1"), (" fe80::1 ", "fe80::1"),
                                         ("bench-07", "bench-07"), ("10.0.0.7", "10.0.0.7")])
def test_ipv6_addresses_are_taken_with_or_without_brackets_and_kept_without(dh, host, saved):
    dh.settings.setHost(host)
    assert dh.settings.hostError == ""
    dh.settings.save()
    assert dh.container.prefs.value.station_host == saved


@pytest.mark.parametrize("host", ["[::1]:47800", "[::1", "[bench]", "bench:80", "be\x00nch", "a\tb"])
def test_a_port_or_a_control_character_in_the_host_is_refused(dh, host):
    dh.settings.setHost(host)
    assert dh.settings.hostError == "A host name or IP address, without a port or spaces"


def test_a_save_that_fails_says_so_not_saved(dh):
    def refuse(_data):
        raise PermissionError(13, "Access is denied")
    dh.container.files.save_preferences = refuse
    dh.settings.setHost("bench-07")
    dh.settings.save()
    assert dh.shell.statusMessage.startswith("Couldn't save preferences")
    # nothing changed: still edited, to save again, and the saved address is still the old one
    assert dh.settings.edited and dh.settings.canSave and dh.settings.host == "bench-07"
    assert dh.container.prefs.value.station_host == "127.0.0.1" and "Saved: 127.0.0.1" in dh.settings.addressNote
    del dh.container.files.save_preferences            # the file can be written again
    dh.settings.save()
    assert dh.container.prefs.value.station_host == "bench-07" and not dh.settings.edited
    assert dh.shell.statusMessage.startswith("Saved the station address bench-07")


@pytest.mark.parametrize("host", ["bench-07]", "bench[07", "[127.0.0.1]", "[bench-07]"])
def test_brackets_are_only_for_an_ipv6_address(dh, host):
    dh.settings.setHost(host)
    assert dh.settings.hostError and dh.settings.edited and not dh.settings.canSave
