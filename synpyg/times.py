"""Synfig layers that modify the timing of their child/context layers."""

from typing import Any

from .base import Param, Property
from .layer import Layer
from .value import Boolean, Real, Time


class TimeLoopLayer(Layer):
    """Repeat a section of the lower layers over the timeline.

    The native SIF parameters ``link_time``, ``local_time`` and ``duration``
    are time values. ``only_for_positive_duration`` and ``symmetrical`` are
    booleans. Synfig treats these parameters as static by default in its UI;
    they remain ordinary values here and can be animated when the native
    layer allows it.

    ``only_positive_duration`` is a shorter Python alias for the native
    ``only_for_positive_duration`` parameter.
    """

    link_time = Param(Time)
    local_time = Param(Time)
    duration = Param(Time)
    only_for_positive_duration = Param(Boolean)
    symmetrical = Param(Boolean)

    DEFAULT_LINK_TIME = 0.0
    DEFAULT_LOCAL_TIME = 0.0
    DEFAULT_DURATION = 1.0
    DEFAULT_ONLY_FOR_POSITIVE_DURATION = False
    DEFAULT_SYMMETRICAL = True

    @property
    def only_positive_duration(self) -> Property:
        """Short alias for ``only_for_positive_duration``."""
        return self.only_for_positive_duration

    @only_positive_duration.setter
    def only_positive_duration(self, value: Any) -> None:
        self.only_for_positive_duration = value

    def __init__(
        self,
        desc: str = "",
        *,
        link_time: Any = None,
        local_time: Any = None,
        duration: Any = None,
        only_for_positive_duration: Any = None,
        only_positive_duration: Any = None,
        symmetrical: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("timeloop", version="0.2", desc=desc, **kwargs)
        if (
            only_for_positive_duration is not None
            and only_positive_duration is not None
        ):
            raise TypeError(
                "specify either only_for_positive_duration or "
                "only_positive_duration, not both"
            )
        self._assign_given(
            link_time=link_time,
            local_time=local_time,
            duration=duration,
            only_for_positive_duration=(
                only_for_positive_duration
                if only_for_positive_duration is not None
                else only_positive_duration
            ),
            symmetrical=symmetrical,
        )


class StroboscopeLayer(Layer):
    """Sample the lower animation at a fixed frequency and hold each sample."""

    frequency = Param(Real)

    DEFAULT_FREQUENCY = 2.0

    def __init__(
        self,
        desc: str = "",
        *,
        frequency: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("stroboscope", version="0.1", desc=desc, **kwargs)
        self._assign_given(frequency=frequency)


class FreeTimeLayer(Layer):
    """Retiming layer controlled by an animatable time-valued parameter.

    Animate ``time`` to define the mapping from the composition's current
    time to the time used by the child layers. This supports speed changes,
    reverse playback and non-linear retiming curves.
    """

    time = Param(Time)

    DEFAULT_TIME = 0.0

    def __init__(
        self,
        desc: str = "",
        *,
        time: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("freetime", version="0.1", desc=desc, **kwargs)
        self._assign_given(time=time)


__all__ = ["TimeLoopLayer", "StroboscopeLayer", "FreeTimeLayer"]
