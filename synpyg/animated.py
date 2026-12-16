from collections.abc import Iterable, Iterator
from copy import deepcopy

from .attrs import FloatAttr, InterpolationAttr, StringAttr, StringEnumAttr, TimeAttr
from .ref import Ref
from .timeutil import TimeBoundary, same_time_value, time_order_key, tosec
from .value import Value, ValueKind, ValueNode
from .base import WithFields, WithXML
from .track.timecmp import same_time as _same_time


def _map_values(fn, *values):
    """Apply a scalar operation recursively to scalar/tuple value data."""
    first = values[0]
    if isinstance(first, tuple):
        return tuple(
            _map_values(fn, *(v[i] for v in values)) for i in range(len(first))
        )
    return fn(*values)


def _scale(value, factor):
    return _map_values(lambda x: x * factor, value)


def _add(*values):
    return _map_values(lambda *xs: sum(xs), *values)


def _sub(a, b):
    return _map_values(lambda x, y: x - y, a, b)


def _component_clamped_tangent(p0, p1, p2, t0, t1, t2):
    """Synfig's component-wise clamped tangent calculation."""
    if t2 == t0:
        return 0.0
    projected = p0 + (p2 - p0) * (t1 - t0) / (t2 - t0)
    if p2 > p0:
        if p1 >= p2 or p1 <= p0:
            return 0.0
        if p1 > projected:
            bias = (projected - p1) / (p2 - projected)
        elif p1 < projected:
            bias = (projected - p1) / (projected - p0)
        else:
            bias = 0.0
    elif p0 > p2:
        if p1 >= p0 or p1 <= p2:
            return 0.0
        if p1 > projected:
            bias = (projected - p1) / (projected - p0)
        elif p1 < projected:
            bias = (projected - p1) / (p2 - projected)
        else:
            bias = 0.0
    else:
        return 0.0
    return (p1 - p0) * (1.0 + bias) / 2.0 + (p2 - p1) * (1.0 - bias) / 2.0


def _clamped_tangent(p0, p1, p2, t0, t1, t2):
    return _map_values(_component_clamped_tangent, p0, p1, p2, t0, t1, t2)


def _hermite(p0, p1, m0, m1, u):
    u2, u3 = u * u, u * u * u
    return _add(
        _scale(p0, 2 * u3 - 3 * u2 + 1),
        _scale(m0, u3 - 2 * u2 + u),
        _scale(p1, -2 * u3 + 3 * u2),
        _scale(m1, u3 - u2),
    )


class Waypoint(WithFields, WithXML):
    # users are expected to use Animated.add_keyframe,
    value: Value | Ref  # child element (or `use`), not an XML attribute, so not a Field
    # Intrusive doubly-linked-list pointers; these are never XML fields.
    _prev: "Waypoint | None" = None
    _next: "Waypoint | None" = None
    _owner: "_WaypointChain | None" = None
    time = TimeAttr(required=True)
    before = InterpolationAttr()
    after = InterpolationAttr()
    tension = FloatAttr()
    temporal_tension = FloatAttr(name="temporal-tension")
    continuity = FloatAttr()
    bias = FloatAttr()

    def _xml_attrs(self):
        attrs = super()._xml_attrs()
        attrs.update(self.__dict__.get("_extra_xml_attrs", {}))
        return attrs

    def to_xml_element(self, et):
        try:
            value = self.value
        except AttributeError:
            at = self.__dict__.get("time")
            raise ValueError(
                "Waypoint has no value" + (f" (time={at!r})" if at is not None else "")
            ) from None
        if not isinstance(value, (Value, Ref)):
            raise TypeError(
                f"Waypoint value must be a Value or a Ref, got {type(value).__name__}"
            )
        if isinstance(value, Ref):  # `use` and a child element exclude each other
            return et.Element("waypoint", {**self._xml_attrs(), "use": value.use})
        element = et.Element("waypoint", self._xml_attrs())
        element.append(value.to_xml_element(et))
        return element

    def __repr__(self) -> str:
        d = self.__dict__
        parts = [f"{k}={d[k]!r}" for k in ("time", "value") if k in d]
        parts += [f"{k}={v!r}" for k, _, v in self._enum_fields() if k != "time"]
        return f"Waypoint({', '.join(parts)})"


class _WaypointChain:
    """Doubly linked, append-oriented storage for an animation's waypoints.

    The small sequence interface keeps existing read-side usage convenient:
    iteration is forward, ``reversed`` is backward, and integer/slice reads
    produce the same results as a list. Mutations are intentionally limited
    to appending and full replacement (the latter is used by action rollback).
    """

    __slots__ = ("_first", "_last", "_length")

    def __init__(self) -> None:
        self._first: Waypoint | None = None
        self._last: Waypoint | None = None
        self._length = 0

    @property
    def first(self) -> Waypoint | None:
        return self._first

    @property
    def last(self) -> Waypoint | None:
        return self._last

    def __len__(self) -> int:
        return self._length

    def __bool__(self) -> bool:
        return self._first is not None

    def __iter__(self) -> Iterator[Waypoint]:
        current = self._first
        while current is not None:
            yield current
            current = current._next

    def __reversed__(self) -> Iterator[Waypoint]:
        current = self._last
        while current is not None:
            yield current
            current = current._prev

    def _at(self, index: int) -> Waypoint:
        if index < 0:
            index += self._length
        if index < 0 or index >= self._length:
            raise IndexError("waypoint index out of range")

        if index < self._length // 2:
            current = self._first
            for _ in range(index):
                assert current is not None
                current = current._next
        else:
            current = self._last
            for _ in range(self._length - index - 1):
                assert current is not None
                current = current._prev
        assert current is not None
        return current

    def __getitem__(self, index: int | slice) -> Waypoint | list[Waypoint]:
        if isinstance(index, slice):
            return list(self)[index]
        if not isinstance(index, int):
            raise TypeError("waypoint indices must be integers or slices")
        return self._at(index)

    def append(self, waypoint: Waypoint) -> None:
        if not isinstance(waypoint, Waypoint):
            raise TypeError(
                f"waypoints must hold Waypoint objects, got {type(waypoint).__name__}"
            )
        if waypoint._owner is not None:
            raise ValueError("a Waypoint cannot belong to more than one animation")
        if waypoint._prev is not None or waypoint._next is not None:
            raise ValueError("cannot append a Waypoint that is already linked")

        # Enforce the same forward-only rule for direct chain appends as for
        # Animated.add_keyframe. Missing times are retained so serialization
        # can report the more specific malformed-Waypoint error.
        last = self._last
        if (
            last is not None
            and "time" in last.__dict__
            and "time" in waypoint.__dict__
            and time_order_key(waypoint.time) < time_order_key(last.time)
            and not same_time_value(waypoint.time, last.time)
        ):
            raise ValueError(
                f"time must be incremental: {waypoint.time!r}s is before the "
                f"previous waypoint at {last.time!r}s"
            )

        waypoint._prev = last
        waypoint._next = None
        waypoint._owner = self
        if last is None:
            self._first = waypoint
        else:
            last._next = waypoint
        self._last = waypoint
        self._length += 1

    def extend(self, waypoints: Iterable[Waypoint]) -> None:
        # Preflight the entire batch so a later bad entry cannot leave an
        # earlier entry linked as a partial extension.
        pending = list(waypoints)
        last_time = self._last.__dict__.get("time") if self._last is not None else None
        seen: set[int] = set()
        for waypoint in pending:
            if not isinstance(waypoint, Waypoint):
                raise TypeError(
                    "waypoints must hold Waypoint objects, "
                    f"got {type(waypoint).__name__}"
                )
            if id(waypoint) in seen:
                raise ValueError("a Waypoint cannot appear twice in an animation")
            seen.add(id(waypoint))
            if (
                waypoint._owner is not None
                or waypoint._prev is not None
                or waypoint._next is not None
            ):
                raise ValueError("a Waypoint cannot be linked more than once")
            if (
                last_time is not None
                and "time" in waypoint.__dict__
                and time_order_key(waypoint.time) < time_order_key(last_time)
                and not same_time_value(waypoint.time, last_time)
            ):
                raise ValueError(
                    f"time must be incremental: {waypoint.time!r}s is before the "
                    f"previous waypoint at {last_time!r}s"
                )
            last_time = waypoint.__dict__.get("time")

        for waypoint in pending:
            self.append(waypoint)

    def __setitem__(self, index: slice, values: Iterable[Waypoint]) -> None:
        # Transaction rollback restores the original waypoint identities via
        # ``waypoints[:] = snapshot``. Arbitrary splicing is deliberately not
        # supported by the append-only timeline.
        if index != slice(None, None, None):
            raise TypeError("only full waypoint-chain replacement is supported")
        replacement = list(values)
        current_ids = {id(waypoint) for waypoint in self}

        # Validate replacement before detaching the current chain.
        seen: set[int] = set()
        previous_time = None
        for waypoint in replacement:
            if not isinstance(waypoint, Waypoint):
                raise TypeError(
                    "waypoints must hold Waypoint objects, "
                    f"got {type(waypoint).__name__}"
                )
            if id(waypoint) in seen:
                raise ValueError("a Waypoint cannot appear twice in an animation")
            seen.add(id(waypoint))
            if waypoint._owner not in (None, self):
                raise ValueError("a Waypoint cannot belong to more than one animation")
            if waypoint._owner is self and id(waypoint) not in current_ids:
                raise ValueError("Waypoint owner does not match this chain")
            if waypoint._owner is None and (
                waypoint._prev is not None or waypoint._next is not None
            ):
                raise ValueError("cannot insert a Waypoint that is already linked")
            if (
                previous_time is not None
                and "time" in waypoint.__dict__
                and time_order_key(waypoint.time) < time_order_key(previous_time)
                and not same_time_value(waypoint.time, previous_time)
            ):
                raise ValueError(
                    "waypoints must be in nondecreasing time order; "
                    f"{waypoint.time!r}s follows {previous_time!r}s"
                )
            previous_time = waypoint.__dict__.get("time")

        for waypoint in list(self):
            waypoint._prev = None
            waypoint._next = None
            waypoint._owner = None
        self._first = self._last = None
        self._length = 0
        for waypoint in replacement:
            self.append(waypoint)

    def __eq__(self, other: object) -> bool:
        try:
            return list(self) == list(other)
        except TypeError:
            return False

    def __repr__(self) -> str:
        return repr(list(self))


def _clone_value_without_identity(value: Value) -> Value:
    """Clone a value tree for a synthetic waypoint without copying XML identity.

    A hold waypoint is a second occurrence of the same value, not a second
    declaration of the same XML node. Copy the value tree so the waypoints do
    not share mutable state, preserve any nested ``Ref`` objects (and their
    targets), and remove ``id``/``guid`` attributes from the copied tree.
    """
    memo = {}

    def preserve_refs(obj, seen):
        oid = id(obj)
        if oid in seen:
            return
        seen.add(oid)
        if isinstance(obj, Ref):
            memo[oid] = obj
            return
        if isinstance(obj, dict):
            children = obj.values()
        elif isinstance(obj, (tuple, list, set, frozenset)):
            children = obj
        else:
            attrs = getattr(obj, "__dict__", None)
            children = attrs.values() if attrs is not None else ()
        for child in children:
            preserve_refs(child, seen)

    preserve_refs(value, set())
    clone = deepcopy(value, memo)

    def clear_identity(obj, seen):
        oid = id(obj)
        if oid in seen:
            return
        seen.add(oid)
        if isinstance(obj, Ref):
            return
        if isinstance(obj, dict):
            children = obj.values()
        elif isinstance(obj, (tuple, list, set, frozenset)):
            children = obj
        else:
            attrs = getattr(obj, "__dict__", None)
            if attrs is None:
                return
            attrs.pop("id", None)
            attrs.pop("guid", None)
            extra = attrs.get("_extra_xml_attrs")
            if isinstance(extra, dict):
                extra.pop("id", None)
                extra.pop("guid", None)
            children = attrs.values()
        for child in children:
            clear_identity(child, seen)

    clear_identity(clone, set())
    return clone


class Animated(WithFields):
    kind: ValueKind

    id = StringAttr()
    guid = StringAttr()
    interpolation = InterpolationAttr()

    def __init__(
        self, kind: ValueKind | type[Value], *, id=None, guid=None, interpolation=None
    ):
        super().__init__()

        kind = ValueKind.of(kind)
        if not kind.tag:
            raise TypeError(f"{kind.name} has no tag and cannot be animated")
        if not getattr(kind.value_type, "animatable", True):
            raise TypeError(f"{kind.name} values cannot be animated")

        self.kind = kind
        self.waypoints = _WaypointChain()

        self._assign_given(id=id, guid=guid, interpolation=interpolation)

    def __repr__(self) -> str:
        parts = [self.kind.name]
        parts += [f"{k}={v!r}" for k, _, v in self._enum_fields()]
        parts.append(f"waypoints={len(self.waypoints)}")
        return f"Animated({', '.join(parts)})"

    def _xml_attrs(self) -> dict[str, str]:
        attrs = super()._xml_attrs()
        attrs.update(self.__dict__.get("_extra_xml_attrs", {}))
        for k in ("id", "guid"):  # an empty id means "none", as for Value
            if attrs.get(k) == "":
                del attrs[k]
        return attrs

    def _reject_self_reference(self, value) -> None:
        if isinstance(value, Ref) and value.target is self:
            raise ValueError("an Animated cannot refer to itself")

    def _check_waypoint(self, w) -> None:
        """Validate a waypoint that may have bypassed ``add_keyframe``."""
        if not isinstance(w, Waypoint):
            raise TypeError(
                f"waypoints must hold Waypoint objects, got {type(w).__name__}"
            )
        if "time" not in w.__dict__:
            raise ValueError("Waypoint has no time")
        value = w.__dict__.get("value")
        if value is None:
            return  # Waypoint.to_xml_element reports the missing value
        at = w.__dict__["time"]
        if isinstance(value, Ref):
            try:
                value.check_kind(self.kind)
            except ValueError as e:
                raise ValueError(f"waypoint at {at!r}s: {e}") from None
            self._reject_self_reference(value)
        elif isinstance(value, ValueNode):
            pass  # Its output kind is supplied by the owning Animated.
        elif isinstance(value, Value) and not isinstance(value, self.kind.value_type):
            raise ValueError(
                f"waypoint at {at!r}s holds {type(value).__name__}, "
                f"but this Animated is of kind {self.kind.name}"
            )
        # anything else is reported by Waypoint.to_xml_element

    def _snapshot_action_state(self):
        """Capture waypoint state for an atomic track action.

        ``add_keyframe`` can append a waypoint or update an existing waypoint
        when ``add=True`` targets the same time. Keep the original list and
        waypoint objects, plus shallow copies of their attributes, so rollback
        restores both list contents and object identity.
        """
        waypoints = self.waypoints
        items = tuple(waypoints)
        states = tuple((waypoint, waypoint.__dict__.copy()) for waypoint in items)
        return waypoints, items, states

    def _restore_action_state(self, snapshot) -> None:
        """Restore a snapshot produced by ``_snapshot_action_state``."""
        waypoints, items, states = snapshot
        self.waypoints = waypoints
        waypoints[:] = items
        for waypoint, attributes in states:
            waypoint.__dict__.clear()
            waypoint.__dict__.update(attributes)

    def to_xml_element(self, et):
        # Validate before serialization: callers may still append hand-built
        # Waypoints directly to the linked chain.
        self._validate_waypoints()
        attrs = {"type": self.kind.tag, **self._xml_attrs()}
        element = et.Element("animated", attrs)

        for child in self.waypoints:
            element.append(child.to_xml_element(et))

        return element

    def add_keyframe(
        self,
        time,
        value,
        *,
        add=False,
        start: float | str | None = None,
        **kwargs,
    ):
        """Append a waypoint; insertion is strictly forward in time.

        ``time`` may be seconds or a time string such as "1.5s", "500ms"
        or "1:30"; frames ("12f") are not accepted. Times are always finite
        floats. A waypoint at the current final time is merged; an earlier
        time is rejected rather than inserted into the middle of the timeline.

        ``start`` is the time an interpolation towards this waypoint begins
        (supplied by the ``To`` action). If no waypoint sits at ``start``, a
        hold waypoint is appended there carrying the value of the latest
        waypoint before it. A synthetic hold cannot be inserted before the
        current final waypoint.
        """
        last = self.waypoints.last
        waypoints = self.waypoints
        # Appending is O(1): the chain enforces the chronological invariant.
        # Validate the tail because add=True and synthetic holds read it.
        if last is not None:
            self._check_waypoint(last)

        w = Waypoint()
        w.time = t = tosec(time)
        w.value = v = self.kind.coerce(value)
        self._reject_self_reference(v)
        w._assign_given(**kwargs)  # None leaves a field unset, as in Animated(...)

        hold = None
        start_exists = False
        if start is not None:
            start = tosec(start)
            if not _same_time(start, t):
                if start > t:
                    raise ValueError(
                        f"start time {start!r}s is after waypoint time {t!r}s"
                    )
                start_exists = False
                # Search back from the tail. Because the chain is chronological,
                # no earlier node can match after we pass below ``start``.
                for waypoint in reversed(waypoints):
                    if _same_time(waypoint.time, start):
                        start_exists = True
                        break
                    if waypoint.time < start:
                        break
                if (
                    not start_exists
                    and last is not None
                    and start < last.time
                    and not _same_time(start, last.time)
                ):
                    raise ValueError(
                        f"start time must not precede the previous waypoint at {last.time!r}s"
                    )
                if not start_exists and last is not None and start > last.time:
                    hold = Waypoint()
                    hold.time = start
                    previous_value = last.value
                    hold.value = (
                        _clone_value_without_identity(previous_value)
                        if isinstance(previous_value, Value)
                        else previous_value
                    )
                elif not start_exists and last is None:
                    # Preserve the established behavior: there is no prior
                    # value to hold before the first keyframe.
                    hold = None

        merge = None
        if last is not None:
            if _same_time(t, last.time):
                merge = last
            elif t < last.time:
                raise ValueError(
                    f"time must be incremental: {t!r}s is before the "
                    f"previous waypoint at {last.time!r}s"
                )

        if add:
            if last is None:
                raise ValueError("No previous waypoint")
            w.value = self.kind.add(last.value, v)

        # All validation and coercion is complete before mutating the chain.
        if hold is not None:
            self.waypoints.append(hold)
        if merge is None:
            self.waypoints.append(w)
        else:
            merge.value = w.value
            merge._assign_given(**kwargs)
        return self

    def _validate_waypoints(self) -> None:
        """Validate waypoint contents and the forward-only time invariant."""
        previous_time = None
        for waypoint in self.waypoints:
            self._check_waypoint(waypoint)
            if (
                previous_time is not None
                and time_order_key(waypoint.time) < time_order_key(previous_time)
                and not same_time_value(waypoint.time, previous_time)
            ):
                raise ValueError(
                    "waypoints must be in nondecreasing time order; "
                    f"{waypoint.time!r}s follows {previous_time!r}s"
                )
            previous_time = waypoint.time

    def _ordered_waypoints(self) -> list[Waypoint]:
        """Compatibility helper returning a validated forward-order list."""
        self._validate_waypoints()
        return list(self.waypoints)

    def resolve_time_boundaries(
        self, *, start_time: float | str, end_time: float | str
    ) -> "Animated":
        """Replace SOT/EOT waypoint markers with a caller-supplied canvas range.

        Parsing keeps the tokens symbolic because the containing timeline is
        not always known at the point an animation is read. Resolve them only
        once the relevant canvas range is available.
        """
        start = tosec(start_time)
        end = tosec(end_time)
        if start > end:
            raise ValueError("start_time must not be after end_time")

        original = [(waypoint, waypoint.time) for waypoint in self.waypoints]
        for waypoint, at in original:
            if at is TimeBoundary.SOT:
                waypoint.time = start
            elif at is TimeBoundary.EOT:
                waypoint.time = end
        try:
            self._validate_waypoints()
        except (TypeError, ValueError):
            for waypoint, at in original:
                waypoint.time = at
            raise
        return self

    def at(self, time: float) -> Value:
        """Evaluate the animation at ``time`` (seconds).

        Values outside the waypoint range are held at the nearest endpoint.
        Between waypoints, the left waypoint's ``after`` and the right
        waypoint's ``before`` settings control the segment. SOT/EOT markers
        must first be resolved with :meth:`resolve_time_boundaries`.
        """
        return self._at(tosec(time), set())

    def _at(self, time: float, seen: set[int]) -> Value:
        if id(self) in seen:
            raise ValueError("cyclic Animated reference while evaluating animation")
        seen.add(id(self))
        try:
            self._validate_waypoints()  # validate before traversing the links
            if any(
                isinstance(waypoint.time, TimeBoundary)
                for waypoint in self.waypoints
            ):
                raise ValueError(
                    "cannot evaluate animation with unresolved SOT/EOT waypoints; "
                    "call resolve_time_boundaries() with the canvas range first"
                )
            if not self.waypoints:
                raise ValueError("cannot evaluate an animation with no waypoints")

            # Validate that every waypoint has a value. Kind and ordering
            # checks were performed by _validate_waypoints().
            for waypoint in self.waypoints:
                if "value" not in waypoint.__dict__:
                    raise ValueError(
                        f"animation contains a waypoint with no value "
                        f"(time={waypoint.time!r}s)"
                    )

            first = self.waypoints.first
            last = self.waypoints.last
            assert first is not None and last is not None

            # Start from the nearer endpoint by timeline distance. Forward
            # samples use ``_next``; samples nearer the end use ``_prev``.
            if time - first.time <= last.time - time:
                left = None
                right = first
                while right is not None and right.time <= time:
                    left = right
                    right = right._next
            else:
                left = last
                right = None
                while left is not None and left.time > time:
                    right = left
                    left = left._prev

            if left is None:
                return self._resolve_waypoint(first, time, seen)
            if right is None or time == left.time:
                return self._resolve_waypoint(left, time, seen)
            if right.time <= left.time:
                return self._resolve_waypoint(left, time, seen)

            start = self._resolve_waypoint(left, time, seen)
            end = self._resolve_waypoint(right, time, seen)
            duration = right.time - left.time
            amount = (time - left.time) / duration

            global_mode = self.__dict__.get("interpolation")
            before = global_mode or right.__dict__.get("before", "auto")
            after = global_mode or left.__dict__.get("after", "auto")
            if "constant" in (before, after):
                return start

            # Synfig's Boolean interpolator is discrete, independent of the
            # waypoint interpolation mode. Other discrete kinds use the Kind
            # implementation's endpoint-switch behavior.
            # Temporal tension changes the time parameterization. Invert the
            # cubic time curve with bisection, as Synfig does for Hermite paths.
            tt0 = left.__dict__.get("temporal_tension", 0.0)
            tt1 = right.__dict__.get("temporal_tension", 0.0)
            if tt0 or tt1:
                target = amount
                lo, hi = 0.0, 1.0
                for _ in range(40):
                    u = (lo + hi) / 2
                    mapped = _hermite(0.0, 1.0, 1.0 - tt0, 1.0 - tt1, u)
                    if mapped < target:
                        lo = u
                    else:
                        hi = u
                amount = (lo + hi) / 2

            # Composite values with their own interpolation operate on the
            # complete value, not on the generic scalar/tuple TCB data path.
            if type(start).interpolate is not Value.interpolate:
                return self.kind.interpolate(start, end, amount)

            if isinstance(start.data, (bool, str)):
                return self.kind.interpolate(start, end, amount)

            if after == "linear" and before == "linear":
                return self.kind.interpolate(start, end, amount)

            # Angles do not use TCB/clamped interpolation in Synfig.
            if self.kind.name == "Angle" and (
                after in ("auto", "clamped") or before in ("auto", "clamped")
            ):
                return self.kind.interpolate(start, end, amount)

            p0, p1 = start.data, end.data
            secant = _sub(p1, p0)
            m0 = secant
            m1 = secant

            if after in ("ease", "halt", "manual"):
                m0 = _scale(secant, 0.0)
            elif after == "auto" and left._prev is not None:
                prev = left._prev
                prev_value = self._resolve_waypoint(prev, time, seen).data
                tension = left.__dict__.get("tension", 0.0)
                continuity = left.__dict__.get("continuity", 0.0)
                bias = left.__dict__.get("bias", 0.0)
                d_prev = _sub(p0, prev_value)
                m0 = _add(
                    _scale(d_prev, (1 - tension) * (1 + continuity) * (1 + bias) / 2),
                    _scale(secant, (1 - tension) * (1 - continuity) * (1 - bias) / 2),
                )
                prev_dt = left.time - prev.time
                if prev_dt > 0:
                    m0 = _scale(m0, duration * 1.5 / (duration * 0.5 + prev_dt))
            elif (
                after == "clamped"
                and left._prev is not None
                and left._prev.time < left.time
            ):
                prev = left._prev
                prev_value = self._resolve_waypoint(prev, time, seen).data
                m0 = _clamped_tangent(
                    prev_value, p0, p1, prev.time, left.time, right.time
                )
            elif after == "clamped":
                m0 = secant

            if before in ("ease", "halt", "manual"):
                m1 = _scale(secant, 0.0)
            elif before == "auto" and right._next is not None:
                nxt = right._next
                next_value = self._resolve_waypoint(nxt, time, seen).data
                tension = right.__dict__.get("tension", 0.0)
                continuity = right.__dict__.get("continuity", 0.0)
                bias = right.__dict__.get("bias", 0.0)
                d_next = _sub(next_value, p1)
                m1 = _add(
                    _scale(secant, (1 - tension) * (1 - continuity) * (1 + bias) / 2),
                    _scale(d_next, (1 - tension) * (1 + continuity) * (1 - bias) / 2),
                )
                next_dt = nxt.time - right.time
                if next_dt > 0:
                    m1 = _scale(m1, duration * 1.5 / (duration * 0.5 + next_dt))
            elif (
                before == "clamped"
                and right._next is not None
                and right._next.time > right.time
            ):
                nxt = right._next
                next_value = self._resolve_waypoint(nxt, time, seen).data
                m1 = _clamped_tangent(
                    p0, p1, next_value, left.time, right.time, nxt.time
                )
            elif before == "clamped":
                m1 = secant

            data = _hermite(p0, p1, m0, m1, amount)
            if isinstance(p0, int) and not isinstance(p0, bool):
                data = int(data + 0.5)
            return self.kind.value_type(data)
        finally:
            seen.remove(id(self))

    def _resolve_waypoint(
        self, waypoint: Waypoint, time: float, seen: set[int]
    ) -> Value:
        value = waypoint.value
        if isinstance(value, Ref):
            target = value.target
            if isinstance(target, str):
                raise ValueError(
                    f"cannot evaluate unresolved reference {target!r}; "
                    "resolve it to a Value or Animated first"
                )
            if isinstance(target, Animated):
                value = target._at(time, seen)
            else:
                value = target
        from .value import ValueNode

        if isinstance(value, ValueNode):
            raise ValueError(
                f"cannot evaluate waypoint at {waypoint.time!r}s: "
                f"{type(value).__name__} value nodes are not evaluatable yet"
            )
        if not isinstance(value, self.kind.value_type):
            raise ValueError(
                f"waypoint at {waypoint.time!r}s has {type(value).__name__}, "
                f"expected {self.kind.name}"
            )
        return value


# src reference : CanvasParser::parse_animated
