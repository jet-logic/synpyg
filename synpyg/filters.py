"""Synfig color and image filter layers."""

from typing import Any

from .base import Param, Property
from .layer import Layer
from .value import Angle, Boolean, Color, Integer, Real, Vector


class ColorCorrectLayer(Layer):
    """Adjust hue, brightness, contrast, exposure, gamma and saturation."""

    hue_adjust = Param(Angle)
    brightness = Param(Real)
    contrast = Param(Real)
    exposure = Param(Real)
    gamma = Param(Real)
    saturation = Param(Real)

    @property
    def exposure_adjustment(self) -> Property:
        return self.exposure

    @exposure_adjustment.setter
    def exposure_adjustment(self, value: Any) -> None:
        self.exposure = value

    @property
    def gamma_adjustment(self) -> Property:
        return self.gamma

    @gamma_adjustment.setter
    def gamma_adjustment(self, value: Any) -> None:
        self.gamma = value

    def __init__(self, desc="", **kwargs):
        super().__init__("colorcorrect", version="0.2", desc=desc, **kwargs)


class ChromaKeyLayer(Layer):
    """Remove a keyed color using bounds and supersampling controls."""

    desaturate = Param(Boolean)
    invert = Param(Boolean)
    key_color = Param(Color)
    lower_bound = Param(Real)
    supersample_height = Param(Integer)
    supersample_width = Param(Integer)
    upper_bound = Param(Real)

    def __init__(self, desc="", **kwargs):
        super().__init__("chromakey", version="0.1", desc=desc, **kwargs)


class LumaKeyLayer(Layer):
    """Convert source luminosity into alpha."""

    def __init__(self, desc="", **kwargs):
        super().__init__("lumakey", version="0.2", desc=desc, **kwargs)


class SuperSampleLayer(Layer):
    """Render lower layers at a larger sample grid and downsample them.

    The current native ``super_sample`` layer schema exposes only width and
    height. Older manual pages mention additional renderer switches; unknown
    parameters from those files are preserved by the XML parser.
    """

    width = Param(Integer)
    height = Param(Integer)

    def __init__(self, desc="", *, width=2, height=2, **kwargs):
        super().__init__("super_sample", version="0.2", desc=desc, **kwargs)
        self._assign_given(width=width, height=height)


class ClampLayer(Layer):
    """Clamp rendered color/alpha components to a configurable range."""

    invert_negative = Param(Boolean)
    clamp_ceiling = Param(Boolean)
    ceiling = Param(Real)
    floor = Param(Real)

    def __init__(
        self,
        desc: str = "",
        *,
        invert_negative: Any = None,
        clamp_ceiling: Any = None,
        ceiling: Any = None,
        floor: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("clamp", version="0.2", desc=desc, **kwargs)
        self._assign_given(
            invert_negative=invert_negative,
            clamp_ceiling=clamp_ceiling,
            ceiling=ceiling,
            floor=floor,
        )


class HalftoneType:
    """Native Halftone pattern enum values."""

    SYMMETRIC = 0
    LIGHT_ON_DARK = 2
    DIAMOND = 3
    STRIPE = 4


class Halftone2Layer(Layer):
    """Two-color halftone screen."""

    origin = Param(Vector)
    angle = Param(Angle)
    size = Param(Vector)
    color_light = Param(Color)
    color_dark = Param(Color)
    type = Param(Integer)

    TYPE_SYMMETRIC = HalftoneType.SYMMETRIC
    TYPE_LIGHT_ON_DARK = HalftoneType.LIGHT_ON_DARK
    TYPE_DIAMOND = HalftoneType.DIAMOND
    TYPE_STRIPE = HalftoneType.STRIPE

    @property
    def mask_origin(self) -> Property:
        return self.origin

    @mask_origin.setter
    def mask_origin(self, value: Any) -> None:
        self.origin = value

    @property
    def mask_angle(self) -> Property:
        return self.angle

    @mask_angle.setter
    def mask_angle(self, value: Any) -> None:
        self.angle = value

    @property
    def mask_size(self) -> Property:
        return self.size

    @mask_size.setter
    def mask_size(self, value: Any) -> None:
        self.size = value

    @property
    def light_color(self) -> Property:
        return self.color_light

    @light_color.setter
    def light_color(self, value: Any) -> None:
        self.color_light = value

    @property
    def dark_color(self) -> Property:
        return self.color_dark

    @dark_color.setter
    def dark_color(self, value: Any) -> None:
        self.color_dark = value

    def __init__(self, desc="", **kwargs):
        super().__init__("halftone2", version="0.1", desc=desc, **kwargs)


class Halftone3Layer(Layer):
    """Three-channel halftone screen.

    Each channel has an independent color and screen origin/angle. The
    bracketed native parameter names are retained in the SIF output.
    """

    origin = Param(Vector)
    size = Param(Vector)
    type = Param(Integer)
    subtractive = Param(Boolean)

    color_0 = Param(Color, name="color[0]")
    tone_0_origin = Param(Vector, name="tone[0].origin")
    tone_0_angle = Param(Angle, name="tone[0].angle")
    color_1 = Param(Color, name="color[1]")
    tone_1_origin = Param(Vector, name="tone[1].origin")
    tone_1_angle = Param(Angle, name="tone[1].angle")
    color_2 = Param(Color, name="color[2]")
    tone_2_origin = Param(Vector, name="tone[2].origin")
    tone_2_angle = Param(Angle, name="tone[2].angle")

    TYPE_SYMMETRIC = HalftoneType.SYMMETRIC
    TYPE_LIGHT_ON_DARK = HalftoneType.LIGHT_ON_DARK
    TYPE_DIAMOND = HalftoneType.DIAMOND
    TYPE_STRIPE = HalftoneType.STRIPE

    def __init__(self, desc="", **kwargs):
        super().__init__("halftone3", version="0.1", desc=desc, **kwargs)


__all__ = [
    "ColorCorrectLayer", "ChromaKeyLayer", "LumaKeyLayer", "Halftone2Layer",
    "Halftone3Layer", "ClampLayer", "SuperSampleLayer", "HalftoneType",
]
