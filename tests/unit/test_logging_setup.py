"""Req 1 session log and req 35 daily log files."""

import datetime as dt
import logging

import pytest

from sibench_ui.app.logging_setup import DailyFileHandler


@pytest.fixture
def make_logger():
    """A logger writing to the handler; afterwards the handler is detached and closed, even if the test failed
    (an open log file would keep tmp_path from being deleted on Windows)."""
    made = []

    def make(handler):
        logger = logging.getLogger(f"test.{id(handler)}")
        logger.propagate = False
        logger.setLevel(logging.DEBUG)
        logger.addHandler(handler)
        made.append((logger, handler))
        return logger
    yield make
    for logger, handler in made:
        logger.removeHandler(handler)
        handler.close()


@pytest.mark.req("35.persist")
def test_daily_log_uses_the_req_35_name_and_format(tmp_path, make_logger):
    handler = DailyFileHandler(tmp_path, today=lambda: dt.date(2026, 10, 27))
    make_logger(handler).warning("Field value out of range")
    handler.close()
    line = (tmp_path / "sibench_2026-10-27.log").read_text(encoding="utf-8").strip()
    assert line.endswith("] [WARNING] Field value out of range")
    stamp = line[1:line.index("]")]
    dt.datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S.%f")
    assert len(stamp.split(".")[1]) == 3  # milliseconds


def test_daily_log_switches_files_at_midnight(tmp_path, make_logger):
    day = [dt.date(2026, 10, 27)]
    handler = DailyFileHandler(tmp_path, today=lambda: day[0])
    logger = make_logger(handler)
    logger.info("before")
    day[0] = dt.date(2026, 10, 28)
    logger.info("after")
    handler.close()
    assert "before" in (tmp_path / "sibench_2026-10-27.log").read_text(encoding="utf-8")
    assert "after" in (tmp_path / "sibench_2026-10-28.log").read_text(encoding="utf-8")


def test_logs_older_than_30_days_are_deleted(tmp_path):
    for name in ("sibench_2026-09-01.log", "sibench_2026-09-30.log", "sibench_2026-10-26.log", "notes.log"):
        (tmp_path / name).write_text("x")
    DailyFileHandler(tmp_path, today=lambda: dt.date(2026, 10, 27)).close()
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == ["notes.log", "sibench_2026-09-30.log", "sibench_2026-10-26.log"]


# ---- found in the third review --------------------------------------------------------------------------------

def test_a_daily_file_that_cant_be_opened_is_tried_again(tmp_path, make_logger, monkeypatch):
    """At midnight the old file was closed, then the new one failed to open: every later line went to the closed
    file and was lost for the rest of the session."""
    monkeypatch.setattr(logging, "raiseExceptions", False)   # handleError would print each failure
    day = [dt.date(2026, 10, 27)]
    handler = DailyFileHandler(tmp_path, today=lambda: day[0])
    logger = make_logger(handler)
    logger.info("day one")
    day[0] = dt.date(2026, 10, 28)
    blocker = tmp_path / "sibench_2026-10-28.log"
    blocker.mkdir()                     # a folder where the file should go: the open fails
    logger.info("lost")
    blocker.rmdir()
    logger.info("day two")
    handler.close()
    assert "day two" in (tmp_path / "sibench_2026-10-28.log").read_text(encoding="utf-8")


def test_an_old_log_that_cant_be_deleted_doesnt_stop_logging(tmp_path, make_logger):
    """On Windows an open file can't be deleted; the error ended the handler's setup, so no daily log at all."""
    old = tmp_path / "sibench_2026-01-01.log"
    old.write_text("x")
    with old.open("a"):   # held open, as by an editor
        handler = DailyFileHandler(tmp_path, today=lambda: dt.date(2026, 10, 27))
    make_logger(handler).info("logged")
    handler.close()
    assert "logged" in (tmp_path / "sibench_2026-10-27.log").read_text(encoding="utf-8")


def test_logging_is_set_up_once_even_when_the_daily_folder_fails(tmp_path, monkeypatch):
    """With no DailyFileHandler to find, a second setup added another console and session handler."""
    from sibench_ui.app import logging_setup
    monkeypatch.setattr(logging_setup, "_installed", False, raising=False)
    root = logging.getLogger()
    before = list(root.handlers)
    level = root.level
    blocked = tmp_path / "not-a-folder"
    blocked.write_text("x")
    try:
        logging_setup.setup_logging(logging.INFO, tmp_path / "session", blocked / "daily")
        added = len(root.handlers) - len(before)
        logging_setup.setup_logging(logging.INFO, tmp_path / "session", blocked / "daily")
        assert len(root.handlers) - len(before) == added
    finally:
        for handler in [h for h in root.handlers if h not in before]:
            root.removeHandler(handler)
            handler.close()
        root.setLevel(level)
