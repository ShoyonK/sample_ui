"""JsonStore reads what people's editors write, and never loses a backup. Found in the third review."""

import json

from sibench_ui.stores.json_store import JsonStore


def test_a_file_saved_with_a_byte_order_mark_loads(tmp_path):
    """Notepad and PowerShell write UTF-8 with a BOM; the file loaded as all defaults (and was backed up)."""
    path = tmp_path / "prefs.json"
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps({"theme": "dark"}).encode("utf-8"))
    store = JsonStore(path, {})
    assert store.load() == {"theme": "dark"}
    assert store.problems == []


def test_a_second_bad_load_doesnt_overwrite_the_first_backup(tmp_path):
    path = tmp_path / "prefs.json"
    store = JsonStore(path, {})
    path.write_text("{ first broken", encoding="utf-8")
    store.load()
    path.write_text("{ second broken", encoding="utf-8")
    store.load()
    backups = sorted(p.read_text(encoding="utf-8") for p in tmp_path.glob("prefs.json*.bak"))
    assert backups == ["{ first broken", "{ second broken"]


def test_the_same_bad_file_loaded_twice_keeps_one_backup(tmp_path):
    path = tmp_path / "prefs.json"
    path.write_text("{ broken", encoding="utf-8")
    store = JsonStore(path, {})
    store.load()
    store.load()
    assert [p.name for p in tmp_path.glob("prefs.json*.bak")] == ["prefs.json.bak"]
