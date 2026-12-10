"""Synfig blur and motion-blur effect layers."""

from typing import Any

from .base import Param, Property
from .layer import Layer
from .value import Boolean, Integer, Real, Time, Vector


class MotionBlurLayer(Layer):
    """Temporal blur controlled by a shutter aperture and sample range."""

    aperture = Param(Time)
    subsamples_factor = Param(Real)
    subsampling_type = Param(Integer)
    subsample_start = Param(Real)
    subsample_end = Param(Real)

    SUBSAMPLING_CONSTANT = 0
    SUBSAMPLING_LINEAR = 1
    SUBSAMPLING_HYPERBOLIC = 2

    def __init__(self, desc="", **kwargs):
        super().__init__("motion_blur", version="0.2", desc=desc, **kwargs)


class BlurLayer(Layer):
    """Conventional blur with a 2D radius and blur-kernel type."""

    size = Param(Vector)
    type = Param(Integer)

    TYPE_BOX = 0
    TYPE_FAST_GAUSSIAN = 1
    TYPE_CROSS_HATCH = 2
    TYPE_GAUSSIAN = 3
    TYPE_DISC = 4

    def __init__(self, desc="", **kwargs):
        super().__init__("blur", version="0.3", desc=desc, **kwargs)


class RadialBlurLayer(Layer):
    """Radially varying blur around an origin point."""

    origin = Param(Vector)
    size = Param(Real)
    fade_out = Param(Boolean)

    @property
    def center(self) -> Property:
        return self.origin

    @center.setter
    def center(self, value: Any) -> None:
        self.origin = value

    def __init__(self, desc="", **kwargs):
        super().__init__("radial_blur", version="0.1", desc=desc, **kwargs)


__all__ = ["MotionBlurLayer", "BlurLayer", "RadialBlurLayer"]
