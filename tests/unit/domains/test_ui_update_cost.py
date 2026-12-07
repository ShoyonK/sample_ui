"""Updates that touch only what changed: list rows, received frames, and clicks that don't re-read the disk."""

from unittest import mock

from station_protocol.framing import FrameReader, decode_body, encode_frame

from sibench_ui.shared.viewmodel import DictListModel


def recorder(model):
    seen = []
    model.modelReset.connect(lambda: seen.append("reset"))
    model.rowsRemoved.connect(lambda _p, first, last: seen.append(("removed", first, last)))
    model.rowsInserted.connect(lambda _p, first, last: seen.append(("inserted", first, last)))
    model.dataChanged.connect(lambda top, _bottom, _roles=None: seen.append(("changed", top.row())))
    return seen


def rows(*numbers):
    return [{"text": str(n)} for n in numbers]


def test_a_full_ring_buffer_drops_one_row_and_adds_one_without_touching_the_rest(qapp):
    model = DictListModel(["text"])
    model.set_items(rows(*range(5)))
    seen = recorder(model)
    model.set_items(rows(*range(1, 6)))
    assert seen == [("removed", 0, 0), ("inserted", 4, 4)]
    assert model.items == rows(*range(1, 6))


def test_appending_inserts_rows_instead_of_resetting(qapp):
    model = DictListModel(["text"])
    seen = recorder(model)
    model.set_items(rows(1))
    model.set_items(rows(1, 2, 3))
    assert seen == [("inserted", 0, 0), ("inserted", 1, 2)]


def test_same_rows_send_nothing_and_an_edit_changes_one_row(qapp):
    model = DictListModel(["text"])
    model.set_items(rows(1, 2, 3))
    seen = recorder(model)
    model.set_items(rows(1, 2, 3))
    model.set_items(rows(1, 9, 3))
    assert seen == [("changed", 1)]


def test_one_row_gone_from_the_middle_removes_only_that_row(qapp):
    """Closing a pop-out window that wasn't the first reset the model, so every other pop-out was rebuilt: back to
    its default place and size, its page reloaded."""
    model = DictListModel(["text"])
    model.set_items(rows(1, 2, 3, 4))
    seen = recorder(model)
    model.set_items(rows(1, 2, 4))
    assert seen == [("removed", 2, 2)]
    assert model.items == rows(1, 2, 4)


def test_one_row_added_in_the_middle_inserts_only_that_row(qapp):
    model = DictListModel(["text"])
    model.set_items(rows(1, 2, 4))
    seen = recorder(model)
    model.set_items(rows(1, 2, 3, 4))
    assert seen == [("inserted", 2, 2)]
    assert model.items == rows(1, 2, 3, 4)


def test_unrelated_rows_reset_the_model(qapp):
    model = DictListModel(["text"])
    model.set_items(rows(1, 2, 3))
    seen = recorder(model)
    model.set_items(rows(7, 8))
    assert seen == ["reset"]
    assert model.items == rows(7, 8)


def test_many_frames_in_one_read_come_out_whole_and_in_order():
    reader = FrameReader()
    data = b"".join(encode_frame({"n": n}) for n in range(500))
    bodies = reader.feed(data[:-3]) + reader.feed(data[-3:])   # the last frame split across two reads
    assert len(bodies) == 500
    assert [decode_body(b)["n"] for b in bodies] == list(range(500))


def test_moving_through_palette_results_does_not_search_again(harness):
    palette = harness.shell.palette
    palette.open()
    palette.setQuery("lp")
    with mock.patch.object(palette, "_entries", wraps=palette._entries) as entries:
        palette.setQuery("lpm")   # typing searches the index built on open
        palette.move(1)
        palette.move(1)
    assert entries.call_count == 0
    assert [r["current"] for r in palette.results.items].index(True) == 2 % palette.results.count


def test_clicking_a_dump_does_not_read_every_dump_file_again(harness):
    dumps = harness.shell.dumps
    harness.take_dump(["BUFC"], name="one")
    harness.take_dump(["BUFC"], name="two")
    assert dumps.files.count == 2
    with mock.patch.object(harness.services.dumps, "files", wraps=harness.services.dumps.files) as files:
        dumps.select(0)
    assert files.call_count == 0
    assert dumps.files.items[0]["selected"] is True


def test_clicking_a_session_or_autosaving_does_not_list_the_sessions_again(harness):
    for name in ("first", "second"):
        harness.ix.answer_next({"name": name})
        harness.shell.sessions.saveSession()
    service = harness.services.sessions
    with mock.patch.object(service, "list", wraps=service.list) as listing:
        harness.shell.sessions.select(1)
        service.autosave()
    assert listing.call_count == 0
    assert harness.shell.sessions.selectedName == harness.shell.sessions.model.items[1]["name"]
    assert harness.shell.sessions.autosaveText.startswith("Auto-saved at")
