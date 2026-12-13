"""ActivityRouter delivers events that beat follow(); HarnessFiles writes atomically and refuses unknown files."""

from __future__ import annotations

import json

import pytest

from bench_kit.observable import Event
from debug_harness.gateway.activities import EARLY_ACTIVITIES, EARLY_PROGRESS, ActivityRouter
from debug_harness.models.station import ActivityFinished, ActivityProgress
from debug_harness.stores.files import SCHEMA_VERSION, HarnessFiles, StoreError


class Source:
    def __init__(self) -> None:
        self.events = Event()


def progress(aid, message="m"):
    return ActivityProgress(aid, "setup", message, 1, 1)


def test_events_before_follow_are_replayed_in_order():
    source, seen = Source(), []
    router = ActivityRouter(source)
    source.events.emit(progress("a1", "first"))
    source.events.emit(ActivityFinished("a1", True, None, None))
    router.follow("a1", lambda p: seen.append(p.message), lambda f: seen.append("done"))
    assert seen == ["first", "done"]


def test_events_after_follow_go_straight_through_and_stop_after_the_finish():
    source, seen = Source(), []
    router = ActivityRouter(source)
    router.follow("a1", lambda p: seen.append(p.message), lambda f: seen.append("done"))
    source.events.emit(progress("a1", "one"))
    source.events.emit(progress("a2", "someone else's"))
    source.events.emit(ActivityFinished("a1", True, None, None))
    source.events.emit(progress("a1", "late"))
    assert seen == ["one", "done"]


def test_early_events_are_kept_for_the_newest_activities_only():
    source = Source()
    router = ActivityRouter(source)
    for i in range(EARLY_ACTIVITIES + 5):
        source.events.emit(progress(f"a{i}"))
    seen = []
    router.follow("a0", seen.append, seen.append)
    assert seen == []


def test_files_round_trip_and_carry_the_schema(tmp_path):
    files = HarnessFiles(tmp_path)
    files.save_draft({"position": 2})
    assert files.load_draft() == {"position": 2}
    assert json.loads((tmp_path / "draft.json").read_text())["schema"] == SCHEMA_VERSION
    assert not list(tmp_path.glob("*.tmp"))


def test_a_newer_file_is_refused_not_guessed_at(tmp_path):
    (tmp_path / "draft.json").write_text(json.dumps({"schema": 99, "draft": {}}))
    with pytest.raises(StoreError, match="schema version 99"):
        HarnessFiles(tmp_path).load_draft()


def test_a_broken_preferences_file_falls_back_to_the_defaults(tmp_path):
    (tmp_path / "preferences.json").write_text("{not json")
    assert HarnessFiles(tmp_path).load_preferences() == {}


def test_profiles_are_listed_by_name_and_names_are_checked(tmp_path):
    files = HarnessFiles(tmp_path)
    files.save_profile("efx cold", {"a": 1})
    files.save_profile("bring-up", {"b": 2})
    assert files.profile_names() == ["bring-up", "efx cold"]
    assert files.load_profile("efx cold") == ({"a": 1}, "")
    with pytest.raises(StoreError):
        files.save_profile("../escape", {})
    with pytest.raises(StoreError, match="No profile named nope"):
        files.load_profile("nope")


def test_an_unfollowed_activity_keeps_only_its_first_progress_and_its_finish():
    """Another window's long run is never followed here: its events must not pile up."""
    source, seen = Source(), []
    router = ActivityRouter(source)
    for i in range(EARLY_PROGRESS + 500):
        source.events.emit(progress("a1", str(i)))
    source.events.emit(ActivityFinished("a1", False, None, None))
    assert len(router._early["a1"]) == EARLY_PROGRESS + 1
    router.follow("a1", lambda p: seen.append(p.message), lambda f: seen.append("done"))
    assert seen == [str(i) for i in range(EARLY_PROGRESS)] + ["done"]
