"""DialogsViewModel's confirm queue and prompt slot (shared/dialogs.py): every request is answered exactly once,
even when an answer's callback asks for another dialog. Found in the third review."""

from sibench_ui.models.dialogs import ConfirmRequest, PromptField, PromptRequest
from sibench_ui.shared.dialogs import DialogsViewModel


def confirm(title):
    return ConfirmRequest(title, "")


def test_a_confirm_asked_from_an_answer_doesnt_push_a_queued_one_aside(qapp):
    dialogs = DialogsViewModel()
    answers: dict = {}
    first = dialogs.confirm_request(confirm("A"))
    dialogs.confirm_request(confirm("B")).then(lambda a: answers.setdefault("B", a.accepted))
    # answering A asks C from its callback, while B waits in the queue
    first.then(lambda _: dialogs.confirm_request(confirm("C")).then(lambda a: answers.setdefault("C", a.accepted)))
    dialogs.answerConfirm(True, False)            # A
    assert dialogs.confirm["title"] == "B"
    dialogs.answerConfirm(True, False)            # B
    assert dialogs.confirm["title"] == "C"
    dialogs.answerConfirm(False, False)           # C
    assert answers == {"B": True, "C": False}
    assert dialogs.confirm == {}


def test_a_prompt_opened_while_cancelling_another_isnt_lost(qapp):
    dialogs = DialogsViewModel()
    request = PromptRequest("Name", [PromptField("name", "Name")])
    answers: list = []
    reopened: list = []

    def on_first(values):
        answers.append(("first", values))
        reopened.append(dialogs.prompt_request(PromptRequest("Again", [PromptField("name", "Name")])))
        reopened[0].then(lambda v: answers.append(("again", v)))

    dialogs.prompt_request(request).then(on_first)
    dialogs.prompt_request(request).then(lambda v: answers.append(("second", v)))
    assert dialogs.prompt["title"] == "Again"     # the callback's prompt is the one on screen
    dialogs.submitPrompt({"name": "x"})
    assert answers == [("first", None), ("second", None), ("again", {"name": "x"})]
