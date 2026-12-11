"""Basic Math & Logic ValueNodes for Synfig."""

from .value import Real, ValueNode
from .ref import Ref


class BinaryOp(ValueNode):
    """Base class for binary operations (add, subtract, multiply, divide)."""

    def __init__(self, lhs, rhs, **kwargs):
        super().__init__(**kwargs)
        self.links["lhs"] = lhs
        self.links["rhs"] = rhs


class Add(BinaryOp):
    """Adds two values."""

    node_type = "add"


class Subtract(BinaryOp):
    """Subtracts rhs from lhs."""

    node_type = "subtract"


class Multiply(BinaryOp):
    """Multiplies two values."""

    node_type = "multiply"


class Divide(BinaryOp):
    """Divides lhs by rhs."""

    node_type = "divide"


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
