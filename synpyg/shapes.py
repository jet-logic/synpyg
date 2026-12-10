"""Native Synfig geometric and spline shape layers."""

from collections.abc import Iterable
from typing import Any

from .base import Param, Property
from .layer import Layer
from .value import (
    Angle,
    Boolean,
    Color,
    DashItemList,
    DynamicList,
    Integer,
    Real,
    Spline,
    Vector,
    WidthPointList,
)


class CircleLayer(Layer):
    color = Param(Color)
    radius = Param(Real)
    feather = Param(Real)
    origin = Param(Vector)
    invert = Param(Boolean)
    falloff = Param(Integer)
    type = Param(Integer)

    def __init__(self, desc="", **kwargs):
        super().__init__("circle", version="0.2", desc=desc, **kwargs)


class RectangleLayer(Layer):
    """Synfig rectangle primitive."""

    color = Param(Color)
    point1 = Param(Vector)
    point2 = Param(Vector)
    expand = Param(Real)
    invert = Param(Boolean)

    def __init__(self, desc="", **kwargs):
        super().__init__("rectangle", version="0.2", desc=desc, **kwargs)


class _FillLayer(Layer):
    """Shared parameters for Synfig's filled geometric layers."""

    color = Param(Color)
    origin = Param(Vector)
    invert = Param(Boolean)
    antialias = Param(Boolean)
    feather = Param(Real)
    blurtype = Param(Integer)
    winding_style = Param(Integer)


class _ShapeLayer(_FillLayer):
    """Shared parameters for layers whose shape is defined by a BLine."""

    bline = Param(Spline)


class StarLayer(_FillLayer):
    """Filled star shape, also supporting regular polygons."""

    radius1 = Param(Real)
    radius2 = Param(Real)
    angle = Param(Angle)
    points = Param(Integer)
    regular_polygon = Param(Boolean)

    @property
    def outer_radius(self) -> Property:
        return self.radius1

    @outer_radius.setter
    def outer_radius(self, value: Any) -> None:
        self.radius1 = value

    @property
    def inner_radius(self) -> Property:
        return self.radius2

    @inner_radius.setter
    def inner_radius(self, value: Any) -> None:
        self.radius2 = value

    def __init__(self, desc: str = "", **kwargs: Any) -> None:
        super().__init__("star", version="0.1", desc=desc, **kwargs)


class PolygonLayer(_FillLayer):
    """Filled polygon defined by an ordered vector list."""

    vector_list = Param(DynamicList)

    def __init__(
        self,
        desc: str = "",
        *,
        points: Iterable[Any] | DynamicList | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("polygon", version="0.1", desc=desc, **kwargs)
        if points is not None:
            self.points = points

    @property
    def points(self) -> Property:
        return self.vector_list

    @points.setter
    def points(self, values: Iterable[Any] | DynamicList) -> None:
        if isinstance(values, DynamicList):
            if values.type not in (None, "vector"):
                raise ValueError("Polygon vector_list must have type 'vector'")
            values = values.items
        try:
            vectors = tuple(Vector.coerce(value) for value in values)
        except TypeError:
            raise TypeError("Polygon points must be an iterable of 2D vectors") from None
        self.vector_list = DynamicList(vectors, type="vector")


class RegionLayer(_ShapeLayer):
    """Filled spline region."""

    def __init__(self, desc="", **kwargs):
        super().__init__("region", version="0.1", desc=desc, **kwargs)


class OutlineLayer(_ShapeLayer):
    """Stroked spline outline."""

    width = Param(Real)
    expand = Param(Real)
    sharp_cusps = Param(Boolean)
    round_tip_begin = Param(Boolean, name="round_tip[0]")
    round_tip_end = Param(Boolean, name="round_tip[1]")
    loopyness = Param(Real)
    homogeneous_width = Param(Boolean)

    def __init__(self, desc="", **kwargs):
        super().__init__("outline", version="0.3", desc=desc, **kwargs)


class AdvancedOutlineLayer(_ShapeLayer):
    """Variable-width spline outline with optional dash pattern."""

    width = Param(Real)
    expand = Param(Real)
    start_tip = Param(Integer)
    end_tip = Param(Integer)
    cusp_type = Param(Integer)
    smoothness = Param(Real)
    homogeneous = Param(Boolean)
    wplist = Param(WidthPointList)
    fast = Param(Boolean)
    dash_enabled = Param(Boolean)
    dilist = Param(DashItemList)
    dash_offset = Param(Real)

    def __init__(self, desc="", **kwargs):
        super().__init__("advanced_outline", version="0.3", desc=desc, **kwargs)


class CheckerBoardLayer(Layer):
    """Checkerboard generator (native layer type ``checker_board``)."""

    color = Param(Color)
    origin = Param(Vector)
    size = Param(Vector)
    antialias = Param(Boolean)

    def __init__(self, desc="", **kwargs):
        super().__init__("checker_board", version="0.2", desc=desc, **kwargs)


CheckerboardLayer = CheckerBoardLayer


__all__ = [
    "CircleLayer", "RectangleLayer", "StarLayer", "PolygonLayer", "RegionLayer",
    "OutlineLayer", "AdvancedOutlineLayer", "CheckerBoardLayer", "CheckerboardLayer",
]
