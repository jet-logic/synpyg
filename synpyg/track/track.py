import math
from copy import copy
from typing import Any, Callable

from .timecmp import snap_time


def check_time(x: float, what: str = "time") -> float:
    """Times and durations are finite numbers >= 0; booleans are not times."""
    if isinstance(x, bool):
        raise TypeError(f"Invalid {what} {x!r}: expected a number, not bool")
    if not (math.isfinite(x) and x >= 0):
        raise ValueError(f"Invalid {what} {x}")
    return x


def add_time(t: float, d: float) -> float:
    """``t + d`` snapped to the time grid; the result must stay finite."""
    result = snap_time(t + d)
    if not math.isfinite(result):
        raise ValueError(f"Invalid resulting time {result}")
    return result


class Track:
    def __init__(
        self,
        hint_dur: float = 1.0,  # 1 sec
        current_time: float = 0,  # sec
    ):
        """Everything on a track is in seconds; convert frames before use."""
        self.hint_dur = check_time(hint_dur, "hint_dur")
        self.current_time = check_time(current_time)

    def advance(self, t: float):
        self.current_time = add_time(self.current_time, check_time(t))
        return self

    def feed(self, cur: "Resolver"):
        """Resolve and run an action at the current track time.

        The track clock advances only after the action's finalizer returns
        normally. Finalizers are not transactional: if one raises after
        mutating targets, those mutations remain, but this call does not
        commit the new track time.
        """
        s, e, f = cur(self.current_time, self.current_time, self.hint_dur)
        duration = e - s
        if not duration >= 0:  # also catches NaN
            raise ValueError(f"Invalid duration {duration}")
        # Check the new track time before running the finalizer, so invalid
        # computed times fail before keyframes are applied. A failure during
        # finalization can still leave earlier target mutations in place.
        # Keep the exact current time for instant actions; add_time() snaps
        # nonzero advances to the track's time grid.
        new_time = (
            self.current_time
            if duration == 0
            else add_time(self.current_time, duration)
        )
        f(self, s, e)
        self.current_time = new_time
        return self

    def sub(self, o: float = 0.0):
        return copy(self).advance(o)

    def __lshift__(self, action: "Proxy"):  # track << action
        return self.feed(action(self))

    __ilshift__ = __lshift__  # track <<= action

    def __matmul__(self, offset: float):  # track @ offset
        return self.sub(offset * 1.0)


Finalizer = Callable[["Track", float, float], Any]
RangeEtc = tuple[float, float, Finalizer]
# A resolver is called as ``(start, base_time, hint_dur)``: ``base_time`` is the
# track time at which the whole action was fed; ``hint_dur`` is the default
# duration for items that do not state one.
Resolver = Callable[[float, float, float], RangeEtc]
Proxy = Callable[["Track"], Resolver]
