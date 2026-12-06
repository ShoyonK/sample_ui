"""The seeded chaos runner (docs/CHAOS_TESTING.md, phase 3).

The full run is marked `chaos` and left out of the normal test run:
    uv run pytest -m chaos                       # 25 seeds x 150 steps
    uv run pytest -m chaos --chaos-seed 7        # replay one seed
    uv run pytest -m chaos --chaos-seeds 300     # the nightly run
A short smoke run stays in the normal suite so the runner itself doesn't rot.
"""

import random

import pytest

from chaos_runner import Run, answer_real_dialogs, play
from sibench_ui.models.dialogs import Alert, ConfirmAnswer, ConfirmRequest, PromptField, PromptRequest
from support import Harness


def test_chaos_smoke(qapp, tmp_path):
    play(seed=0, steps=60, home=tmp_path)


@pytest.mark.chaos
def test_chaos(qapp, tmp_path, request, chaos_seed):
    play(seed=chaos_seed, steps=request.config.getoption("--chaos-steps"), home=tmp_path)


def test_the_window_variant_answers_the_real_dialogs_with_the_scripted_answers(qapp, tmp_path):
    """Otherwise its take_dump never names a dump, and confirmations queue unanswered behind each other."""
    h = Harness(tmp_path, real_dialogs=True)
    ix, dialogs = h.container.interactions, h.container.dialogs
    first = ix.confirm(ConfirmRequest("First", "?"))
    second = ix.confirm(ConfirmRequest("Second", "?"))
    named = ix.prompt(PromptRequest("Name this dump", [PromptField("name", "Dump name", "dump")]))
    ix.alert(Alert("Station busy", "Try again", "warning"))
    h.ix.answer_next(ConfirmAnswer(True, True))   # for the first; the second gets the scripted default (declined)

    answer_real_dialogs(Run(0, h, random.Random(0)))
    assert (first.result, second.result) == (ConfirmAnswer(True, True), ConfirmAnswer(False))
    assert named.result is None                       # nothing queued: cancelled, as ScriptedInteractions would
    assert not dialogs.confirm and not dialogs.prompt and not dialogs.alert

    named = ix.prompt(PromptRequest("Name this dump", [PromptField("name", "Dump name", "dump")]))
    h.ix.answer_next({"name": "chaos_1"})
    answer_real_dialogs(Run(0, h, random.Random(0)))
    assert named.result == {"name": "chaos_1"}
    h.container.stop()
