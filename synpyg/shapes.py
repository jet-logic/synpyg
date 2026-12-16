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
    Gradient,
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


class FilledRectangleLayer(Layer):
    """Filled rectangle with independent feathering and bevel controls.

    This is distinct from ``RectangleLayer``: its native SIF type is
    ``filled_rectangle`` and it stores separate X/Y feather values plus the
    bevel and circular-bevel flag.
    """

    color = Param(Color)
    point1 = Param(Vector)
    point2 = Param(Vector)
    feather_x = Param(Real)
    feather_y = Param(Real)
    bevel = Param(Real)
    bev_circle = Param(Boolean, name="bevCircle")

    @property
    def keep_bevel_circular(self) -> Property:
        """Friendly alias for Synfig's native ``bevCircle`` parameter."""
        return self.bev_circle

    @keep_bevel_circular.setter
    def keep_bevel_circular(self, value: Any) -> None:
        self.bev_circle = value

    def __init__(self, desc="", **kwargs):
        super().__init__("filled_rectangle", version="0.1", desc=desc, **kwargs)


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


class PlantLayer(Layer):
    """Procedural plant grown along a Synfig BLine spline.

    The SIF vocabulary uses ``bline``, ``velocity``, ``perp_velocity`` and
    ``size``. The friendlier ``vertices``, ``tangential_velocity``,
    ``perpendicular_velocity`` and ``stem_size`` aliases mirror the labels in
    Synfig's documentation.
    """

    PARAM_ALIASES = {
        "vertices": "bline",
        "tangential_velocity": "velocity",
        "perpendicular_velocity": "perp_velocity",
        "stem_size": "size",
    }

    bline = Param(Spline)
    origin = Param(Vector)
    gradient = Param(Gradient)
    split_angle = Param(Angle)
    gravity = Param(Vector)
    velocity = Param(Real)
    perp_velocity = Param(Real)
    size = Param(Real)
    size_as_alpha = Param(Boolean)
    reverse = Param(Boolean)
    step = Param(Real)
    seed = Param(Integer)
    splits = Param(Integer)
    sprouts = Param(Integer)
    random_factor = Param(Real)
    drag = Param(Real)
    use_width = Param(Boolean)

    @property
    def vertices(self) -> Property:
        """The BLine spline, using the label shown in Synfig's UI."""
        return self.bline

    @vertices.setter
    def vertices(self, value: Any) -> None:
        self.bline = value

    @property
    def tangential_velocity(self) -> Property:
        return self.velocity

    @tangential_velocity.setter
    def tangential_velocity(self, value: Any) -> None:
        self.velocity = value

    @property
    def perpendicular_velocity(self) -> Property:
        return self.perp_velocity

    @perpendicular_velocity.setter
    def perpendicular_velocity(self, value: Any) -> None:
        self.perp_velocity = value

    @property
    def stem_size(self) -> Property:
        return self.size

    @stem_size.setter
    def stem_size(self, value: Any) -> None:
        self.size = value

    def __init__(
        self,
        desc: str = "",
        *,
        bline: Any = None,
        vertices: Any = None,
        origin: Any = None,
        gradient: Any = None,
        split_angle: Any = None,
        gravity: Any = None,
        velocity: Any = None,
        tangential_velocity: Any = None,
        perp_velocity: Any = None,
        perpendicular_velocity: Any = None,
        size: Any = None,
        stem_size: Any = None,
        size_as_alpha: Any = None,
        reverse: Any = None,
        step: Any = None,
        seed: Any = None,
        splits: Any = None,
        sprouts: Any = None,
        random_factor: Any = None,
        drag: Any = None,
        use_width: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("plant", version="0.1", desc=desc, **kwargs)
        for native_value, alias_value, native, alias in (
            (bline, vertices, "bline", "vertices"),
            (velocity, tangential_velocity, "velocity", "tangential_velocity"),
            (
                perp_velocity,
                perpendicular_velocity,
                "perp_velocity",
                "perpendicular_velocity",
            ),
            (size, stem_size, "size", "stem_size"),
        ):
            if native_value is not None and alias_value is not None:
                raise TypeError(f"specify either {native} or {alias}, not both")

        self._assign_given(
            bline=bline if bline is not None else vertices,
            origin=origin,
            gradient=gradient,
            split_angle=split_angle,
            gravity=gravity,
            velocity=velocity if velocity is not None else tangential_velocity,
            perp_velocity=(
                perp_velocity if perp_velocity is not None else perpendicular_velocity
            ),
            size=size if size is not None else stem_size,
            size_as_alpha=size_as_alpha,
            reverse=reverse,
            step=step,
            seed=seed,
            splits=splits,
            sprouts=sprouts,
            random_factor=random_factor,
            drag=drag,
            use_width=use_width,
        )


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
    "CircleLayer", "RectangleLayer", "FilledRectangleLayer", "StarLayer", "PolygonLayer", "RegionLayer",
    "OutlineLayer", "AdvancedOutlineLayer", "CheckerBoardLayer", "CheckerboardLayer",
    "PlantLayer",
]
