"""Synfig stylization effect layers."""

from typing import Any

from .base import Param, Property
from .layer import Layer
from .value import Angle, Boolean, Color, Integer, Real, Vector


class BevelLayer(Layer):
    """Add directional highlights and shadows around opaque edges."""

    type = Param(Integer)
    color1 = Param(Color)
    color2 = Param(Color)
    angle = Param(Angle)
    depth = Param(Real)
    softness = Param(Real)
    use_luma = Param(Boolean)
    solid = Param(Boolean)
    # UI-only origin handle retained by Synfig's native parameter vocabulary.
    fake_origin = Param(Vector)

    TYPE_BOX = 0
    TYPE_FAST_GAUSSIAN = 1
    TYPE_CROSS = 2
    TYPE_GAUSSIAN = 3
    TYPE_DISC = 4

    @property
    def hi_color(self) -> Property:
        return self.color1

    @hi_color.setter
    def hi_color(self, value: Any) -> None:
        self.color1 = value

    @property
    def lo_color(self) -> Property:
        return self.color2

    @lo_color.setter
    def lo_color(self, value: Any) -> None:
        self.color2 = value

    @property
    def light_angle(self) -> Property:
        return self.angle

    @light_angle.setter
    def light_angle(self, value: Any) -> None:
        self.angle = value

    @property
    def depth_of_bevel(self) -> Property:
        return self.depth

    @depth_of_bevel.setter
    def depth_of_bevel(self, value: Any) -> None:
        self.depth = value

    @property
    def blur_type(self) -> Property:
        return self.type

    @blur_type.setter
    def blur_type(self, value: Any) -> None:
        self.type = value

    def __init__(
        self,
        desc: str = "",
        *,
        type: Any = None,
        blur_type: Any = None,
        color1: Any = None,
        hi_color: Any = None,
        color2: Any = None,
        lo_color: Any = None,
        angle: Any = None,
        light_angle: Any = None,
        depth: Any = None,
        depth_of_bevel: Any = None,
        softness: Any = None,
        use_luma: Any = None,
        solid: Any = None,
        fake_origin: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("bevel", version="0.3", desc=desc, **kwargs)
        for primary, alias, label in (
            (type, blur_type, "type or blur_type"),
            (color1, hi_color, "color1 or hi_color"),
            (color2, lo_color, "color2 or lo_color"),
            (angle, light_angle, "angle or light_angle"),
            (depth, depth_of_bevel, "depth or depth_of_bevel"),
        ):
            if primary is not None and alias is not None:
                raise TypeError(f"specify only one of {label}")
        self._assign_given(
            type=type if type is not None else blur_type,
            color1=color1 if color1 is not None else hi_color,
            color2=color2 if color2 is not None else lo_color,
            angle=angle if angle is not None else light_angle,
            depth=depth if depth is not None else depth_of_bevel,
            softness=softness,
            use_luma=use_luma,
            solid=solid,
            fake_origin=fake_origin,
        )


class ShadeLayer(Layer):
    """Create a blurred drop shadow from the lower-layer alpha."""

    PARAM_ALIASES = {"offset": "origin"}

    color = Param(Color)
    origin = Param(Vector)
    size = Param(Vector)
    type = Param(Integer)
    invert = Param(Boolean)

    TYPE_BOX = 0
    TYPE_FAST_GAUSSIAN = 1
    TYPE_CROSS = 2
    TYPE_GAUSSIAN = 3
    TYPE_DISC = 4

    @property
    def offset(self) -> Property:
        """Legacy/UI spelling for the native ``origin`` parameter."""
        return self.origin

    @offset.setter
    def offset(self, value: Any) -> None:
        self.origin = value

    @property
    def blur_type(self) -> Property:
        return self.type

    @blur_type.setter
    def blur_type(self, value: Any) -> None:
        self.type = value

    def __init__(
        self,
        desc: str = "",
        *,
        color: Any = None,
        origin: Any = None,
        offset: Any = None,
        size: Any = None,
        type: Any = None,
        blur_type: Any = None,
        invert: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("shade", version="0.2", desc=desc, **kwargs)
        if origin is not None and offset is not None:
            raise TypeError("specify either origin or offset, not both")
        if type is not None and blur_type is not None:
            raise TypeError("specify either type or blur_type, not both")
        self._assign_given(
            color=color,
            origin=origin if origin is not None else offset,
            size=size,
            type=type if type is not None else blur_type,
            invert=invert,
        )


__all__ = ["BevelLayer", "ShadeLayer"]
