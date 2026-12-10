"""Native Synfig transformation layers."""

import math
from typing import Any

from .base import Param, Property
from .layer import Layer
from .value import Angle, Real, Vector


class TranslateLayer(Layer):
    """Translate the rendering of lower layers by an offset vector."""

    origin = Param(Vector)

    @property
    def offset(self) -> Property:
        return self.origin

    @offset.setter
    def offset(self, value: Any) -> None:
        self.origin = value

    def __init__(
        self, desc: str = "", *, origin: Any = None, offset: Any = None, **kwargs: Any
    ) -> None:
        super().__init__("translate", version="0.1", desc=desc, **kwargs)
        if origin is not None and offset is not None:
            raise TypeError("specify either origin or offset, not both")
        self._assign_given(origin=origin if origin is not None else offset)


class RotateLayer(Layer):
    """Rotate lower layers around ``origin`` by an angle in degrees."""

    origin = Param(Vector)
    amount = Param(Angle)

    @property
    def angle(self) -> Property:
        return self.amount

    @angle.setter
    def angle(self, value: Any) -> None:
        self.amount = value

    def __init__(
        self,
        desc: str = "",
        *,
        origin: Any = None,
        amount: Any = None,
        angle: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("rotate", version="0.1", desc=desc, **kwargs)
        if amount is not None and angle is not None:
            raise TypeError("specify either amount or angle, not both")
        self._assign_given(origin=origin, amount=amount if amount is not None else angle)


class ZoomLayer(Layer):
    """Uniformly scale lower layers around ``center``.

    Synfig stores the natural logarithm of the linear scale factor in its
    native ``amount`` parameter. ``factor`` and ``scale`` expose a conventional
    positive multiplicative scale instead.
    """

    PARAM_ALIASES = {"origin": "center"}

    amount = Param(Real)
    center = Param(Vector)

    @property
    def origin(self) -> Property:
        return self.center

    @origin.setter
    def origin(self, value: Any) -> None:
        self.center = value

    @property
    def factor(self) -> float:
        value = self.amount.value
        if value is None:
            return 1.0
        if not isinstance(value, Real):
            raise TypeError(
                "factor is only available for a static real amount; "
                "use amount directly for animated or referenced values"
            )
        return math.exp(value.data)

    @factor.setter
    def factor(self, value: Any) -> None:
        if isinstance(value, bool):
            raise TypeError("zoom factor must be a positive finite number")
        try:
            value = float(value)
        except (TypeError, ValueError, OverflowError):
            raise TypeError("zoom factor must be a positive finite number") from None
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"zoom factor must be positive and finite, got {value!r}")
        self.amount = math.log(value)

    @property
    def scale(self) -> float:
        return self.factor

    @scale.setter
    def scale(self, value: Any) -> None:
        self.factor = value

    def __init__(
        self,
        desc: str = "",
        *,
        amount: Any = None,
        center: Any = None,
        origin: Any = None,
        factor: Any = None,
        scale: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("zoom", version="0.1", desc=desc, **kwargs)
        if center is not None and origin is not None:
            raise TypeError("specify either center or origin, not both")
        if factor is not None and scale is not None:
            raise TypeError("specify either factor or scale, not both")
        linear_scale = factor if factor is not None else scale
        if amount is not None and linear_scale is not None:
            raise TypeError("specify either native amount or linear factor, not both")
        self._assign_given(amount=amount, center=center if center is not None else origin)
        if linear_scale is not None:
            self.factor = linear_scale


ScaleLayer = ZoomLayer


class StretchLayer(Layer):
    """Stretch lower layers independently along the X and Y axes."""

    amount = Param(Vector)
    center = Param(Vector)

    @property
    def stretch(self) -> Property:
        return self.amount

    @stretch.setter
    def stretch(self, value: Any) -> None:
        self.amount = value

    def __init__(
        self,
        desc: str = "",
        *,
        amount: Any = None,
        stretch: Any = None,
        center: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("stretch", version="0.1", desc=desc, **kwargs)
        if amount is not None and stretch is not None:
            raise TypeError("specify either amount or stretch, not both")
        self._assign_given(amount=amount if amount is not None else stretch, center=center)


__all__ = ["TranslateLayer", "RotateLayer", "ZoomLayer", "ScaleLayer", "StretchLayer"]
