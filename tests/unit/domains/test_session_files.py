"""A session is found by the name saved in it, not by its file name. Found in the third review."""

import json


def sessions(harness):
    return harness.services.sessions


def test_two_names_that_make_one_file_name_dont_overwrite_each_other(harness):
    """"A/B" and "A_B" both make A_B.json: saving one replaced the other."""
    s = sessions(harness)
    s.save("A_B")
    s.save("A/B")
    assert sorted(info.name for info in s.list()) == ["A/B", "A_B"]
    assert not s.exists("A:B")


def test_a_session_file_renamed_by_hand_loads_and_deletes_by_its_listed_name(harness):
    s = sessions(harness)
    info = s.save("Bench day")
    info.path.rename(info.path.with_name("copy.json"))
    assert [i.name for i in s.list()] == ["Bench day"]
    assert s.preview("Bench day")["session_name"] == "Bench day"
    s.load("Bench day")                          # it raised "Couldn't read session Bench day"
    s.delete("Bench day")
    assert s.list() == []


def test_saving_again_overwrites_the_same_file(harness):
    s = sessions(harness)
    first = s.save("Run 1")
    second = s.save("Run 1")
    assert first.path == second.path and len(s.list()) == 1
    assert json.loads(second.path.read_text(encoding="utf-8"))["created"] == first.created
