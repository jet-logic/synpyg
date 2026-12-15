"""Basic Math & Logic ValueNodes for Synfig."""

from .animated import Animated
from .value import Angle, Color, Gradient, Integer, Real, Time, Value, ValueNode, Vector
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
    return _MATH_TYPES[tag].coerce(value)


class _MathNode(ValueNode):
    """A value node whose XML carries the ``type`` of the value it produces.

    The type is taken from ``type=`` or else from the main links. It stays
    unknown (and is not written) if those are all unresolved ``use`` strings.
    """

    allowed_types: tuple[str, ...] = ()
    main_links: tuple[str, ...] = ()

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
