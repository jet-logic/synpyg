"""Math & Logic ValueNodes for Synfig.

Link names, defaults and type rules follow Synfig's ``LinkableValueNode``
classes (``synfig-core/src/synfig/valuenodes``).
"""

from .animated import Animated
from .value import (
    Angle,
    Boolean,
    Color,
    Gradient,
    Integer,
    Real,
    Time,
    Value,
    ValueNode,
    Vector,
)
from .ref import Ref


class BinaryOp(ValueNode):
    """Base class for binary operations (add, subtract, multiply, divide)."""

    def __init__(self, lhs, rhs, **kwargs):
        super().__init__(**kwargs)
        self.links["lhs"] = lhs
        self.links["rhs"] = rhs


class Multiply(BinaryOp):
    """Multiplies two values."""

    node_type = "multiply"


class Divide(BinaryOp):
    """Divides lhs by rhs."""

    node_type = "divide"


_MATH_TYPES: dict[str, type[Value]] = {
    cls.tag: cls for cls in (Angle, Color, Gradient, Integer, Real, Time, Vector)
}
# Every type a math or logic node can carry on a link.
_LINK_TYPES: dict[str, type[Value]] = {**_MATH_TYPES, Boolean.tag: Boolean}


def _output_tag(value: object) -> str | None:
    """The Synfig type name a link produces, or ``None`` if it is unknown."""
    if isinstance(value, Ref):
        value = value.target
    if isinstance(value, Animated):
        return value.kind.tag
    if isinstance(value, ValueNode):
        return value.output_type
    if isinstance(value, Value):
        return value.tag
    return None


def _link(value: object, tag: str | None, name: str) -> "Value | Animated | Ref":
    """Validate a link, wrapping raw data in a constant of type ``tag``."""
    if isinstance(value, (Value, Animated, Ref)):
        found = _output_tag(value)
        if tag and found and found != tag:
            raise ValueError(f"link {name!r} must be {tag}, got {found}")
        return value
    if tag is None:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise TypeError(f"link {name!r}: pass type= or a Value for {value!r}")
        tag = Real.tag
    return _LINK_TYPES[tag].coerce(value)


class _MathNode(ValueNode):
    """A value node whose XML carries the ``type`` of the value it produces.

    The type is taken from ``type=`` or else from the main links. It stays
    unknown (and is not written) if those are all unresolved ``use`` strings.
    """

    typed = True  # the XML element carries a ``type`` attribute
    allowed_types: tuple[str, ...] = ()
    main_links: tuple[str, ...] = ()
    link_names: tuple[str, ...] = ()  # XML link names, in document order

    def _init_type(self, type: str | None, values: tuple[object, ...]) -> str | None:
        found = {tag for tag in map(_output_tag, values) if tag}
        if type:
            found.add(type)
        if len(found) > 1:
            raise ValueError(f"{self.node_type}: mixed types {sorted(found)}")
        tag = found.pop() if found else None
        if tag is None and any(
            isinstance(v, (int, float)) and not isinstance(v, bool) for v in values
        ):
            tag = Real.tag
        if tag is not None and tag not in self.allowed_types:
            raise ValueError(f"{self.node_type} does not support type {tag!r}")
        self._type = tag
        return tag

    @property
    def output_type(self) -> str | None:
        if self._type:
            return self._type
        # a Ref may only now be resolvable
        for name in self.main_links:
            if tag := _output_tag(self.links[name]):
                return tag
        return None

    def to_xml_element(self, et):
        element = super().to_xml_element(et)
        if tag := self.output_type:
            element.set("type", tag)
        return element


class _ScaledBinaryOp(BinaryOp, _MathNode):
    """``(lhs op rhs) * scalar``, the form Synfig uses for add and subtract."""

    allowed_types = tuple(_MATH_TYPES)
    main_links = ("lhs", "rhs")
    link_names = ("lhs", "rhs", "scalar")

    def __init__(self, lhs, rhs, scalar=1.0, *, type: str | None = None, **kwargs):
        ValueNode.__init__(self, **kwargs)
        tag = self._init_type(type, (lhs, rhs))
        self.links["lhs"] = _link(lhs, tag, "lhs")
        self.links["rhs"] = _link(rhs, tag, "rhs")
        self.links["scalar"] = _link(scalar, Real.tag, "scalar")


class Add(_ScaledBinaryOp):
    """Adds two values and multiplies the sum by ``scalar``."""

    node_type = "add"


class Subtract(_ScaledBinaryOp):
    """Subtracts rhs from lhs and multiplies the difference by ``scalar``."""

    node_type = "subtract"


class Scale(_MathNode):
    """Multiplies ``link`` by the real ``scalar``."""

    node_type = "scale"
    allowed_types = ("angle", "color", "integer", "real", "time", "vector")
    main_links = ("link",)
    link_names = ("link", "scalar")

    def __init__(self, link, scalar=1.0, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        tag = self._init_type(type, (link,))
        self.links["link"] = _link(link, tag, "link")
        self.links["scalar"] = _link(scalar, Real.tag, "scalar")


class Reciprocal(_MathNode):
    """``1 / link``; gives ``±infinite`` when ``abs(link) < epsilon``."""

    node_type = "reciprocal"
    allowed_types = ("real",)
    main_links = ("link",)
    link_names = ("link", "epsilon", "infinite")

    def __init__(
        self,
        link,
        epsilon=0.000001,
        infinite=999999.0,
        *,
        type: str | None = "real",
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._init_type(type or "real", (link,))
        self.links["link"] = _link(link, Real.tag, "link")
        self.links["epsilon"] = _link(epsilon, Real.tag, "epsilon")
        self.links["infinite"] = _link(infinite, Real.tag, "infinite")


class _FixedNode(_MathNode):
    """A node whose output type and link types are fixed by Synfig.

    ``link_types`` maps each link name, in XML order, to the type it carries.
    The first entry of ``allowed_types`` is the output type unless ``type=``
    picks another allowed one. Constructor parameters are named after the XML
    links so that the parser can pass them through as keyword arguments.
    """

    link_types: dict[str, str] = {}

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        cls.link_names = tuple(cls.link_types)

    def _set_links(self, type: str | None, **links) -> None:
        self._init_type(type or self.allowed_types[0], ())
        for name, tag in self.link_types.items():
            self.links[name] = _link(links[name], tag, name)


# -- Math -----------------------------------------------------------------


class Exp(_FixedNode):
    """``scale * e ** exp`` (Synfig's Exponential)."""

    node_type = "exp"
    allowed_types = ("real",)
    link_types = {"exp": "real", "scale": "real"}

    def __init__(self, exp=0.0, scale=1.0, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._set_links(type, exp=exp, scale=scale)


class Sine(_FixedNode):
    """``amp * sin(angle)``; ``angle`` is an Angle (raw numbers are degrees)."""

    node_type = "sine"
    allowed_types = ("real",)
    link_types = {"angle": "angle", "amp": "real"}

    def __init__(self, angle=90.0, amp=1.0, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._set_links(type, angle=angle, amp=amp)


class Cos(_FixedNode):
    """``amp * cos(angle)``; ``angle`` is an Angle (raw numbers are degrees)."""

    node_type = "cos"
    allowed_types = ("real",)
    link_types = {"angle": "angle", "amp": "real"}

    def __init__(self, angle=0.0, amp=1.0, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._set_links(type, angle=angle, amp=amp)


class Atan2(_FixedNode):
    """The angle ``atan2(y, x)``."""

    node_type = "atan2"
    allowed_types = ("angle",)
    link_types = {"x": "real", "y": "real"}

    def __init__(self, x=1.0, y=0.0, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._set_links(type, x=x, y=y)


class Logarithm(_FixedNode):
    """``log(link)``; gives ``-infinite`` when ``link < epsilon``."""

    node_type = "logarithm"
    allowed_types = ("real",)
    link_types = {"link": "real", "epsilon": "real", "infinite": "real"}

    def __init__(
        self,
        link,
        epsilon=0.000001,
        infinite=999999.0,
        *,
        type: str | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._set_links(type, link=link, epsilon=epsilon, infinite=infinite)


class Power(_FixedNode):
    """``base ** power``; ``epsilon`` and ``infinite`` guard the undefined cases."""

    node_type = "power"
    allowed_types = ("real",)
    link_types = {
        "base": "real",
        "power": "real",
        "epsilon": "real",
        "infinite": "real",
    }

    def __init__(
        self,
        base,
        power=1.0,
        epsilon=0.000001,
        infinite=999999.0,
        *,
        type: str | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._set_links(
            type, base=base, power=power, epsilon=epsilon, infinite=infinite
        )


class Range(_MathNode):
    """Clamps ``link`` to ``[min, max]`` (angle, integer, real or time).

    The XML lists the links as ``min``, ``max``, ``link``; the Python
    signature puts the clamped value first.
    """

    node_type = "range"
    allowed_types = ("angle", "integer", "real", "time")
    main_links = ("min", "max", "link")
    link_names = ("min", "max", "link")

    def __init__(self, link, min, max, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        tag = self._init_type(type, (min, max, link))
        self.links["min"] = _link(min, tag, "min")
        self.links["max"] = _link(max, tag, "max")
        self.links["link"] = _link(link, tag, "link")


class DotProduct(_FixedNode):
    """The dot product of two vectors (a real), or the angle between them.

    ``type="angle"`` gives ``acos(lhs . rhs / (|lhs| |rhs|))``.
    """

    node_type = "dotproduct"
    allowed_types = ("real", "angle")
    link_types = {"lhs": "vector", "rhs": "vector"}

    def __init__(self, lhs, rhs, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._set_links(type, lhs=lhs, rhs=rhs)


class VectorLength(_FixedNode):
    """The length of ``vector``."""

    node_type = "vectorlength"
    allowed_types = ("real",)
    link_types = {"vector": "vector"}

    def __init__(self, vector, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._set_links(type, vector=vector)


class VectorAngle(_FixedNode):
    """The angle between ``vector`` and the X axis."""

    node_type = "vectorangle"
    allowed_types = ("angle",)
    link_types = {"vector": "vector"}

    def __init__(self, vector, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._set_links(type, vector=vector)


class VectorX(_FixedNode):
    """The X component of ``vector``."""

    node_type = "vectorx"
    allowed_types = ("real",)
    link_types = {"vector": "vector"}

    def __init__(self, vector, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._set_links(type, vector=vector)


class VectorY(_FixedNode):
    """The Y component of ``vector``."""

    node_type = "vectory"
    allowed_types = ("real",)
    link_types = {"vector": "vector"}

    def __init__(self, vector, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._set_links(type, vector=vector)


# -- Logic ----------------------------------------------------------------


class And(_FixedNode):
    """True only if both ``link1`` and ``link2`` are true."""

    node_type = "and"
    allowed_types = ("bool",)
    link_types = {"link1": "bool", "link2": "bool"}

    def __init__(self, link1, link2, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._set_links(type, link1=link1, link2=link2)


class Or(_FixedNode):
    """True if ``link1``, ``link2`` or both are true."""

    node_type = "or"
    allowed_types = ("bool",)
    link_types = {"link1": "bool", "link2": "bool"}

    def __init__(self, link1, link2, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._set_links(type, link1=link1, link2=link2)


class Not(_FixedNode):
    """The opposite of ``link``."""

    node_type = "not"
    allowed_types = ("bool",)
    link_types = {"link": "bool"}

    def __init__(self, link, *, type: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._set_links(type, link=link)


class Compare(_FixedNode):
    """Compares two reals; each flag enables one outcome that counts as true.

    The result is true if ``greater`` and ``lhs > rhs``, or ``equal`` and
    ``lhs == rhs``, or ``less`` and ``lhs < rhs``.
    """

    node_type = "compare"
    allowed_types = ("bool",)
    link_types = {
        "lhs": "real",
        "rhs": "real",
        "greater": "bool",
        "equal": "bool",
        "less": "bool",
    }

    def __init__(
        self,
        lhs,
        rhs,
        greater=False,
        equal=False,
        less=False,
        *,
        type: str | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._set_links(
            type, lhs=lhs, rhs=rhs, greater=greater, equal=equal, less=less
        )


class Switch(ValueNode):
    """Selects between two values based on a boolean condition."""

    node_type = "switch"

    def __init__(self, condition, if_true, if_false, **kwargs):
        super().__init__(**kwargs)
        self.links["condition"] = condition
        self.links["if_true"] = if_true
        self.links["if_false"] = if_false


class Step(ValueNode):
    """Outputs 'before' value until 'time', then outputs 'after' value."""

    node_type = "step"

    def __init__(self, time, before, after, **kwargs):
        super().__init__(**kwargs)
        self.links["time"] = time
        self.links["before"] = before
        self.links["after"] = after


class DuplicateIndex(ValueNode):
    """Index range consumed by Synfig's Duplicate layer.

    The native ValueNode tag is ``duplicate`` and its three links are named
    ``from``, ``to`` and ``step``. Python cannot use ``from`` as a keyword
    argument, so the public constructor uses ``start`` and ``end``; XML parsing
    can still pass the native names through ``**kwargs``.
    """

    node_type = "duplicate"

    def __init__(self, start=0.0, end=3.0, step=1.0, **kwargs):
        identity = {
            name: kwargs.pop(name)
            for name in ("id", "guid")
            if name in kwargs
        }
        start = kwargs.pop("from", kwargs.pop("from_value", start))
        end = kwargs.pop("to", kwargs.pop("to_value", end))
        if kwargs:
            unknown = ", ".join(sorted(kwargs))
            raise TypeError(f"unexpected DuplicateIndex argument(s): {unknown}")
        super().__init__(**identity)
        self.links["from"] = (
            start if isinstance(start, Ref) else Real.coerce(start)
        )
        self.links["to"] = end if isinstance(end, Ref) else Real.coerce(end)
        self.links["step"] = step if isinstance(step, Ref) else Real.coerce(step)

    @classmethod
    def check_value(cls, value):
        if isinstance(value, cls):
            return value
        if isinstance(value, dict):
            return cls(**value)
        if isinstance(value, (tuple, list)) and len(value) == 3:
            return cls(*value)
        raise ValueError("DuplicateIndex expects (from, to, step) or a mapping")

    @property
    def start(self):
        return self.links["from"]

    @property
    def end(self):
        return self.links["to"]

    @property
    def step(self):
        return self.links["step"]


# Descriptive alias for code that wants to distinguish this from the layer.
DuplicateIndexValueNode = DuplicateIndex
