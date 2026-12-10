"""Synfig gradient-generating layers."""

from typing import Any

from .base import Param, Property
from .layer import Layer
from .value import Angle, Boolean, Gradient, Integer, Real, Spline, Vector


class _GradientLayer(Layer):
    """Shared gradient parameter for Synfig's geometric gradient layers."""

    gradient = Param(Gradient)


class LinearGradientLayer(_GradientLayer):
    p1 = Param(Vector)
    p2 = Param(Vector)
    loop = Param(Boolean)
    zigzag = Param(Boolean)

    def __init__(self, desc="", **kwargs):
        super().__init__("linear_gradient", version="0.0", desc=desc, **kwargs)


class RadialGradientLayer(_GradientLayer):
    center = Param(Vector)
    radius = Param(Real)
    loop = Param(Boolean)
    zigzag = Param(Boolean)

    def __init__(self, desc="", **kwargs):
        super().__init__("radial_gradient", version="0.1", desc=desc, **kwargs)


class ConicalGradientLayer(_GradientLayer):
    center = Param(Vector)
    light_angle = Param(Angle)
    symmetric = Param(Boolean)

    def __init__(self, desc="", **kwargs):
        super().__init__("conical_gradient", version="0.1", desc=desc, **kwargs)


class SpiralGradientLayer(_GradientLayer):
    center = Param(Vector)
    radius = Param(Real)
    angle = Param(Angle)
    clockwise = Param(Boolean)

    def __init__(self, desc="", **kwargs):
        super().__init__("spiral_gradient", version="0.1", desc=desc, **kwargs)


class CurveGradientLayer(_GradientLayer):
    """Gradient that follows a Synfig BLine curve."""

    PARAM_ALIASES = {"offset": "origin", "vertices": "bline"}

    origin = Param(Vector)
    width = Param(Real)
    bline = Param(Spline)
    loop = Param(Boolean)
    zigzag = Param(Boolean)
    perpendicular = Param(Boolean)
    fast = Param(Boolean)

    @property
    def offset(self) -> Property:
        """Friendly alias for the native ``origin`` displacement."""
        return self.origin

    @offset.setter
    def offset(self, value: Any) -> None:
        self.origin = value

    @property
    def vertices(self) -> Property:
        """Friendly alias for the native ``bline`` spline."""
        return self.bline

    @vertices.setter
    def vertices(self, value: Any) -> None:
        self.bline = value

    def __init__(
        self,
        desc: str = "",
        *,
        origin: Any = None,
        offset: Any = None,
        width: Any = None,
        bline: Any = None,
        vertices: Any = None,
        gradient: Any = None,
        loop: Any = None,
        zigzag: Any = None,
        perpendicular: Any = None,
        fast: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("curve_gradient", version="0.1", desc=desc, **kwargs)
        if origin is not None and offset is not None:
            raise TypeError("specify either origin or offset, not both")
        if bline is not None and vertices is not None:
            raise TypeError("specify either bline or vertices, not both")
        self._assign_given(
            origin=origin if origin is not None else offset,
            width=width,
            bline=bline if bline is not None else vertices,
            gradient=gradient,
            loop=loop,
            zigzag=zigzag,
            perpendicular=perpendicular,
            fast=fast,
        )


class NoiseGradientLayer(_GradientLayer):
    """Procedural noise gradient (native SIF layer type ``noise``).

    Synfig's XML parameter names are retained: ``seed``, ``smooth``,
    ``speed`` and ``super_sample``. The longer names below are Python aliases
    for the labels shown in the UI and documentation.
    """

    PARAM_ALIASES = {
        "random_seed": "seed",
        "interpolation": "smooth",
        "animation_speed": "speed",
        "super_sampling": "super_sample",
    }

    seed = Param(Integer)
    size = Param(Vector)
    smooth = Param(Integer)
    detail = Param(Integer)
    speed = Param(Real)
    turbulent = Param(Boolean)
    do_alpha = Param(Boolean)
    super_sample = Param(Boolean)

    @property
    def random_seed(self) -> Property:
        return self.seed

    @random_seed.setter
    def random_seed(self, value: Any) -> None:
        self.seed = value

    @property
    def interpolation(self) -> Property:
        return self.smooth

    @interpolation.setter
    def interpolation(self, value: Any) -> None:
        self.smooth = value

    @property
    def animation_speed(self) -> Property:
        return self.speed

    @animation_speed.setter
    def animation_speed(self, value: Any) -> None:
        self.speed = value

    @property
    def super_sampling(self) -> Property:
        return self.super_sample

    @super_sampling.setter
    def super_sampling(self, value: Any) -> None:
        self.super_sample = value

    def __init__(
        self,
        desc: str = "",
        *,
        seed: Any = None,
        random_seed: Any = None,
        size: Any = None,
        smooth: Any = None,
        interpolation: Any = None,
        detail: Any = None,
        speed: Any = None,
        animation_speed: Any = None,
        turbulent: Any = None,
        do_alpha: Any = None,
        super_sample: Any = None,
        super_sampling: Any = None,
        gradient: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("noise", version="0.0", desc=desc, **kwargs)
        for primary, alias, label in (
            (seed, random_seed, "seed"),
            (smooth, interpolation, "interpolation"),
            (speed, animation_speed, "animation speed"),
            (super_sample, super_sampling, "super sampling"),
        ):
            if primary is not None and alias is not None:
                raise TypeError(f"specify either native {label} name or its alias, not both")
        self._assign_given(
            gradient=gradient,
            seed=seed if seed is not None else random_seed,
            size=size,
            smooth=smooth if smooth is not None else interpolation,
            detail=detail,
            speed=speed if speed is not None else animation_speed,
            turbulent=turbulent,
            do_alpha=do_alpha,
            super_sample=super_sample if super_sample is not None else super_sampling,
        )


# ``Noise`` is the native SIF layer name; the longer spelling avoids
# confusion with Synfig's separate Noise Distort layer (``noise_distort``).
NoiseLayer = NoiseGradientLayer


__all__ = [
    "LinearGradientLayer",
    "RadialGradientLayer",
    "ConicalGradientLayer",
    "SpiralGradientLayer",
    "CurveGradientLayer",
    "NoiseGradientLayer",
    "NoiseLayer",
]
