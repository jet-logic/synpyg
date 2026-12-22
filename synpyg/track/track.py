import math
from copy import copy, deepcopy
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


def _snapshot_action_target(target):
    """Capture target state before a finalizer mutates it.

    Targets may provide the explicit ``_snapshot_action_state`` /
    ``_restore_action_state`` pair. For simple duck-typed targets, fall back
    to a deep copy of ``__dict__``. Slot-based or otherwise non-copyable
    targets must implement the explicit pair.
    """
    snapshotter = getattr(target, "_snapshot_action_state", None)
    restorer = getattr(target, "_restore_action_state", None)
    if callable(snapshotter) and callable(restorer):
        return "hook", snapshotter()
    if callable(snapshotter) or callable(restorer):
        raise TypeError(
            f"{type(target).__name__} must implement both "
            "_snapshot_action_state() and _restore_action_state()"
        )

    attributes = getattr(target, "__dict__", None)
    if attributes is None:
        raise TypeError(
            f"{type(target).__name__} is a track action target but cannot be "
            "snapshotted; implement _snapshot_action_state() and "
            "_restore_action_state()"
        )
    try:
        return "dict", deepcopy(attributes)
    except Exception as exc:
        raise TypeError(
            f"{type(target).__name__} cannot be snapshotted; implement "
            "_snapshot_action_state() and _restore_action_state()"
        ) from exc


def _restore_action_target(target, snapshot) -> None:
    mode, state = snapshot
    if mode == "hook":
        target._restore_action_state(state)
    else:
        attributes = target.__dict__
        attributes.clear()
        attributes.update(state)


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

        The track clock and declared target states commit only after the
        action's finalizer returns normally. If it raises, all declared
        targets are restored to their pre-action state.
        """
        s, e, f = cur(self.current_time, self.current_time, self.hint_dur)
        duration = e - s
        if not duration >= 0:  # also catches NaN
            raise ValueError(f"Invalid duration {duration}")
        # Check the new track time before running the finalizer, so invalid
        # computed times fail before any target is snapshotted or modified.
        # Keep the exact current time for instant actions; add_time() snaps
        # nonzero advances to the track's time grid.
        new_time = (
            self.current_time
            if duration == 0
            else add_time(self.current_time, duration)
        )

        # Snapshot every participant before executing any child finalizer.
        # This makes nested Seq/Par actions one transaction and also ensures
        # that a snapshot failure cannot occur after a partial mutation.
        targets = {}
        for target in getattr(f, "_transaction_targets", ()):
            targets.setdefault(id(target), target)
        snapshots = [
            (target, _snapshot_action_target(target))
            for target in targets.values()
        ]

        try:
            f(self, s, e)
        except BaseException as action_error:
            rollback_errors = []
            for target, snapshot in reversed(snapshots):
                try:
                    _restore_action_target(target, snapshot)
                except BaseException as rollback_error:
                    rollback_errors.append(rollback_error)
            if rollback_errors:
                details = "; ".join(
                    f"{type(error).__name__}: {error}" for error in rollback_errors
                )
                raise RuntimeError(
                    f"Track action failed and rollback also failed: {details}"
                ) from action_error
            raise

        self.current_time = new_time
        return self

    def sub(self, o: float = 0.0):
        return copy(self).advance(o)

    def __lshift__(self, action: "Proxy"):  # track << action
        return self.feed(action(self))

    __ilshift__ = __lshift__  # track <<= action

    def __matmul__(self, offset: float):  # track @ offset
        # Validate before multiplying: bool is an int subclass, so True * 1.0
        # would otherwise become 1.0 and bypass check_time's bool rejection.
        offset = check_time(offset, "offset")
        return self.sub(offset * 1.0)


Finalizer = Callable[["Track", float, float], Any]
RangeEtc = tuple[float, float, Finalizer]
# A resolver is called as ``(start, base_time, hint_dur)``: ``base_time`` is the
# track time at which the whole action was fed; ``hint_dur`` is the default
# duration for items that do not state one.
Resolver = Callable[[float, float, float], RangeEtc]
Proxy = Callable[["Track"], Resolver]
