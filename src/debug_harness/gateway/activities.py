"""ActivityRouter: hands each activity.progress / activity.finished event to whoever started that activity.

The station promises no order between a start call's reply and the activity's events, so an activity's first
progress, or even its finish, can arrive before follow() is called for it. Those events wait here (for the
newest few activities) and are replayed, in order, when follow() asks. Only the first few progress events of
each are kept: a start reply comes right after its activity's first events, so an activity still unfollowed after
that is someone else's (another window's run), and keeping all its events would grow without bound.
"""

from __future__ import annotations

from collections import OrderedDict
from typing import Callable, Dict, List, Tuple, Union

from debug_harness.gateway.port import EventSource
from debug_harness.models.station import ActivityFinished, ActivityProgress

Progress = Callable[[ActivityProgress], None]
Done = Callable[[ActivityFinished], None]
EARLY_ACTIVITIES = 32
EARLY_PROGRESS = 16     # progress events kept per unfollowed activity; its finish is always kept
Event = Union[ActivityProgress, ActivityFinished]


class ActivityRouter:
    def __init__(self, source: EventSource) -> None:
        self._followed: Dict[str, Tuple[Progress, Done]] = {}
        self._early: "OrderedDict[str, List[Event]]" = OrderedDict()
        source.events.connect(self._on_event)

    def follow(self, activity_id: str, on_progress: Progress, on_done: Done) -> None:
        self._followed[activity_id] = (on_progress, on_done)
        for event in self._early.pop(activity_id, []):
            self._deliver(event)

    def _on_event(self, event: object) -> None:
        if not isinstance(event, (ActivityProgress, ActivityFinished)):
            return
        if event.activity_id in self._followed:
            self._deliver(event)
            return
        early = self._early.setdefault(event.activity_id, [])
        if any(isinstance(e, ActivityFinished) for e in early):
            return          # nothing comes after an activity's finish: a repeat is dropped
        if isinstance(event, ActivityFinished) or len(early) < EARLY_PROGRESS:
            early.append(event)
        while len(self._early) > EARLY_ACTIVITIES:
            self._early.popitem(last=False)

    def _deliver(self, event: Event) -> None:
        pair = self._followed.get(event.activity_id)
        if pair is None:
            return          # already finished: a repeated or late event
        if isinstance(event, ActivityProgress):
            pair[0](event)
        else:
            del self._followed[event.activity_id]
            pair[1](event)
