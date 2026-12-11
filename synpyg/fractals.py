"""Synfig fractal and metaball generator layers."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .base import Param
from .layer import Layer
from .value import Angle, Boolean, Color, DynamicList, Gradient, Integer, Real, Vector


def _take_layer_params(kwargs: dict[str, Any], names: tuple[str, ...]) -> dict[str, Any]:
    """Remove declared layer parameters from kwargs, leaving layer options."""
    return {name: kwargs.pop(name) for name in names if name in kwargs}


class MandelbrotLayer(Layer):
    """Render the Mandelbrot fractal using Synfig's native parameter schema."""

    iterations = Param(Integer)
    bailout = Param(Real)
    break_set = Param(Boolean)
    distort_inside = Param(Boolean)
    shade_inside = Param(Boolean)
    solid_inside = Param(Boolean)
    invert_inside = Param(Boolean)
    gradient_inside = Param(Gradient)
    offset_inside = Param(Real)
    loop_inside = Param(Boolean)
    distort_outside = Param(Boolean)
    shade_outside = Param(Boolean)
    solid_outside = Param(Boolean)
    invert_outside = Param(Boolean)
    gradient_outside = Param(Gradient)
    smooth_outside = Param(Boolean)
    offset_outside = Param(Real)
    scale_outside = Param(Real)

    _PARAMS = (
        "iterations", "bailout", "break_set", "distort_inside", "shade_inside",
        "solid_inside", "invert_inside", "gradient_inside", "offset_inside",
        "loop_inside", "distort_outside", "shade_outside", "solid_outside",
        "invert_outside", "gradient_outside", "smooth_outside", "offset_outside",
        "scale_outside",
    )

    def __init__(self, desc: str = "", **kwargs: Any) -> None:
        params = _take_layer_params(kwargs, self._PARAMS)
        super().__init__("mandelbrot", version="0.2", desc=desc, **kwargs)
        self._assign_given(**params)


class JuliaLayer(Layer):
    """Render a Julia set fractal."""

    inside_color = Param(Color)
    outside_color = Param(Color)
    color_shift = Param(Angle)
    iterations = Param(Integer)
    seed_point = Param(Vector)
    bailout = Param(Real)
    distort_inside = Param(Boolean)
    shade_inside = Param(Boolean)
    solid_inside = Param(Boolean)
    invert_inside = Param(Boolean)
    color_inside = Param(Boolean)
    distort_outside = Param(Boolean)
    shade_outside = Param(Boolean)
    solid_outside = Param(Boolean)
    invert_outside = Param(Boolean)
    color_outside = Param(Boolean)
    color_cycle = Param(Boolean)
    smooth_outside = Param(Boolean)
    break_set = Param(Boolean)

    _PARAMS = (
        "inside_color", "outside_color", "color_shift", "iterations", "seed_point",
        "bailout", "distort_inside", "shade_inside", "solid_inside",
        "invert_inside", "color_inside", "distort_outside", "shade_outside",
        "solid_outside", "invert_outside", "color_outside", "color_cycle",
        "smooth_outside", "break_set",
    )

    def __init__(self, desc: str = "", **kwargs: Any) -> None:
        params = _take_layer_params(kwargs, self._PARAMS)
        super().__init__("julia", version="0.2", desc=desc, **kwargs)
        self._assign_given(**params)


def _typed_dynamic_list(
    value: Any,
    value_type: type,
    list_type: str,
    *,
    name: str,
) -> DynamicList:
    """Coerce a sequence to a DynamicList with a native item type."""
    if isinstance(value, DynamicList):
        if value.type not in (None, list_type):
            raise ValueError(
                f"{name} DynamicList type must be {list_type!r}, got {value.type!r}"
            )
        items = value.items
    else:
        if isinstance(value, (str, bytes)) or not isinstance(value, Iterable):
            raise TypeError(f"{name} must be a sequence or DynamicList")
        items = value
    return DynamicList(
        (value_type.coerce(item) for item in items),
        type=list_type,
    )


class MetaballsLayer(Layer):
    """Generate metaballs from center points, radii, and weights."""

    gradient = Param(Gradient)
    balls = Param(DynamicList)
    radii = Param(DynamicList)
    weights = Param(DynamicList)
    gradient_left = Param(Real)
    gradient_right = Param(Real)
    positive_only = Param(Boolean)

    _PARAMS = (
        "gradient", "balls", "radii", "weights", "gradient_left",
        "gradient_right", "positive_only",
    )

    def __setattr__(self, key: str, value: Any) -> None:
        if value is not None:
            if key == "balls":
                value = _typed_dynamic_list(value, Vector, "vector", name="balls")
            elif key in ("radii", "weights"):
                value = _typed_dynamic_list(value, Real, "real", name=key)
        super().__setattr__(key, value)

    def __init__(self, desc: str = "", **kwargs: Any) -> None:
        params = _take_layer_params(kwargs, self._PARAMS)
        super().__init__("metaballs", version="0.1", desc=desc, **kwargs)
        self._assign_given(**params)


__all__ = ["MandelbrotLayer", "JuliaLayer", "MetaballsLayer"]
