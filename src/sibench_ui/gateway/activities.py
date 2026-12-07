"""ActivityTracker: hands each activity.progress / activity.finished event to whoever started that activity.

Sequence runs, test runs, chamber waits and ECA captures all report this way; the starter calls follow() with the
activity id the start call returned, and stops hearing about it once it finishes.

A finish can be lost: the link to the station drops while the activity ends, or an event goes missing (the
client then refetches sys.status). So the tracker also watches the status: once the activity's owner (its DUT
position or instrument) shows idle and its activity.finished still hasn't come GRACE_MS later, the activity is
finished here, as interrupted. The grace is there because the station may send the status change before the
finish. An owner that still shows busy is left alone: that's a run that hasn't ended (docs/CHAOS_TESTING.md, open
question 1).
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable, Dict, Optional

from sibench_ui.gateway.errors import ApiError, ErrorCode
from sibench_ui.gateway.port import EventSource
from sibench_ui.gateway.scheduler import Handle, Scheduler
from sibench_ui.models.station import ActivityFinished, ActivityProgress, StationStatus, StatusChanged

Progress = Callable[[ActivityProgress], None]
Done = Callable[[ActivityFinished], None]

GRACE_MS = 2000   # how long an idle owner's activity.finished may still be on its way
EARLY_FINISHES = 32   # finishes nobody follows yet, kept for a start reply that's still on its way
LOST_FINISH = ("The station isn't running this any more, but its result never arrived (the connection to the "
               "station dropped or an update was lost). Check the station's log for how it ended.")


@dataclass
class _Followed:
    on_progress: Progress
    on_done: Done
    position: int
    instrument_id: str
    check: Optional[Handle] = None   # the grace timer, while the owner shows idle


class ActivityTracker:
    """Routes activity events to the callbacks registered for that activity id; finishes, as interrupted, one
    whose owner the station shows idle without its finish having arrived."""

    def __init__(self, source: EventSource, scheduler: Scheduler) -> None:
        self._scheduler = scheduler
        self._followed: Dict[str, _Followed] = {}
        # The station promises no order between a start call's reply and the activity's events (STATION_API.md:
        # "no ordering between replies"), so a quick activity can finish before follow() is called for it.
        # Its finish waits here; the oldest go first (most belong to other clients' activities).
        self._early: "OrderedDict[str, ActivityFinished]" = OrderedDict()
        self._status: Optional[StationStatus] = None
        self._stopped = False
        source.events.connect(self._on_event)

    def follow(self, activity_id: str, on_progress: Progress, on_done: Done, position: int = 0,
               instrument_id: str = "") -> None:
        """Calls on_progress for each progress event, then on_done once when it finishes (and forgets it).
        position or instrument_id: what the activity runs on, so a status showing it idle can be noticed."""
        early = self._early.pop(activity_id, None)
        if early is not None:   # it already finished, before its start call's reply arrived
            on_done(early)
            return
        previous = self._followed.get(activity_id)
        if previous is not None and previous.check is not None:
            previous.check.cancel()
        followed = _Followed(on_progress, on_done, position, instrument_id)
        self._followed[activity_id] = followed
        # Its owner may already show idle, with no status change coming to notice it: check after the grace too
        if self._owner_idle(followed):
            followed.check = self._scheduler.later(GRACE_MS, lambda: self._recheck(activity_id))

    def stop(self) -> None:
        """On exit: cancels the grace timers, so none fires into services that are being torn down (when SiBench
        runs inside another program's Qt event loop, that loop keeps running after the window closes)."""
        for followed in self._followed.values():
            if followed.check is not None:
                followed.check.cancel()
                followed.check = None
        # Forgotten too: a status event during teardown armed new grace timers for the ones still followed
        self._followed.clear()
        self._early.clear()
        self._stopped = True

    def _on_event(self, event: object) -> None:
        if self._stopped:
            return
        if isinstance(event, ActivityProgress) and event.activity_id in self._followed:
            self._followed[event.activity_id].on_progress(event)
        elif isinstance(event, ActivityFinished) and event.activity_id in self._followed:
            followed = self._followed.pop(event.activity_id)
            if followed.check is not None:
                followed.check.cancel()
            followed.on_done(event)
        elif isinstance(event, ActivityFinished):
            self._early[event.activity_id] = event
            while len(self._early) > EARLY_FINISHES:
                self._early.popitem(last=False)
        elif isinstance(event, StatusChanged):
            self._status = event.status
            for activity_id, followed in list(self._followed.items()):
                if followed.check is None and self._owner_idle(followed):
                    followed.check = self._scheduler.later(GRACE_MS, lambda a=activity_id: self._recheck(a))

    def _owner_idle(self, followed: _Followed) -> bool:
        status = self._status
        if status is None:
            return False
        if followed.instrument_id:
            owner = next((i for i in status.instruments if i.id == followed.instrument_id), None)
        else:
            owner = next((p for p in status.positions if p.position == followed.position), None)
        return owner is not None and owner.activity == "idle"

    def _recheck(self, activity_id: str) -> None:
        followed = self._followed.get(activity_id)
        if followed is None:
            return
        followed.check = None
        if self._owner_idle(followed):   # still idle on the latest status, and still no finish
            del self._followed[activity_id]
            followed.on_done(ActivityFinished(activity_id, followed.position, False,
                                              error=ApiError(ErrorCode.INTERNAL, LOST_FINISH),
                                              instrument_id=followed.instrument_id))
