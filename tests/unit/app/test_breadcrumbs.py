"""UI breadcrumbs (app/breadcrumbs.py): a container given a breadcrumb records what the user does, next to the
station calls it causes: pages, DUT switches, windows, confirmations and prompts."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from sibench_ui.app.container import ServiceContainer
from sibench_ui.gateway.fake import FakeStationGateway
from sibench_ui.gateway.scheduler import ManualScheduler
from sibench_ui.models.dialogs import ConfirmRequest, PromptField, PromptRequest
from sibench_ui.shared.interactions import ScriptedInteractions


def _container(qapp, tmp_path) -> Tuple[ServiceContainer, ScriptedInteractions, List[Tuple[str, Dict[str, Any]]]]:
    crumbs: List[Tuple[str, Dict[str, Any]]] = []
    scripted = ScriptedInteractions()
    container = ServiceContainer(FakeStationGateway(ManualScheduler()), tmp_path, ManualScheduler(), "test",
                                 scripted, breadcrumb=lambda event, **fields: crumbs.append((event, fields)))
    return container, scripted, crumbs


def test_pages_positions_and_windows_leave_breadcrumbs(qapp, tmp_path):
    container, _, crumbs = _container(qapp, tmp_path)
    shell = container.shell
    shell.navigate("watch")
    shell.navigate("watch")   # no change, no breadcrumb
    container.state.set_position(2)
    windows = getattr(shell, "windows")
    windows.open("logger")
    key = windows.open_keys()[0]
    windows.close(key)
    assert crumbs == [("navigate", {"page": "watch"}), ("set_position", {"position": 2}),
                      ("window_open", {"key": key}), ("window_close", {"key": key})]


def test_dialog_answers_leave_breadcrumbs_and_still_reach_the_caller(qapp, tmp_path):
    container, scripted, crumbs = _container(qapp, tmp_path)
    scripted.answer_next(True)
    scripted.answer_next({"name": "before"})
    answers: List[Any] = []
    container.interactions.confirm(ConfirmRequest("Write register?", "")).then(answers.append)
    prompt = PromptRequest("Name the dump", [PromptField("name", "Name")])
    container.interactions.prompt(prompt).then(answers.append)
    container.interactions.prompt(prompt).then(answers.append)   # nothing queued: cancelled
    assert answers[0].accepted and answers[1:] == [{"name": "before"}, None]
    assert crumbs == [("confirm_answer", {"title": "Write register?", "accepted": True}),
                      ("prompt_submit", {"title": "Name the dump", "values": {"name": "before"}}),
                      ("prompt_submit", {"title": "Name the dump", "cancelled": True})]
    container.interactions.toast("info", "passed on")
    assert scripted.toasts == [("info", "passed on")]
