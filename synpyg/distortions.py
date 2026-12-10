"""Synfig distortion and warp layers."""

from typing import Any

from .base import Param, Property
from .layer import Layer
from .value import Angle, Boolean, Integer, Real, Vector, Spline


class StretchLayer(Layer):
    """Stretch lower layers independently along the X and Y axes.

    The native ``amount`` is a two-component scale vector; ``center`` is the
    point about which the stretch is applied. This is Synfig's Stretch layer
    (in the Distortions category), not the uniform Zoom/Scale layer.
    """

    amount = Param(Vector)
    center = Param(Vector)

    @property
    def stretch(self) -> Property:
        """Alias for the native two-component ``amount`` parameter."""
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
        self._assign_given(
            amount=amount if amount is not None else stretch,
            center=center,
        )


class TwirlLayer(Layer):
    """Twirl the lower layers around a center point.

    ``rotations`` is a Synfig Angle value. ``angle`` is a convenience alias
    for the same native parameter.
    """

    center = Param(Vector)
    radius = Param(Real)
    rotations = Param(Angle)
    distort_inside = Param(Boolean)
    distort_outside = Param(Boolean)

    @property
    def angle(self) -> Property:
        """Alias for the native ``rotations`` angle parameter."""
        return self.rotations

    @angle.setter
    def angle(self, value: Any) -> None:
        self.rotations = value

    def __init__(
        self,
        desc: str = "",
        *,
        center: Any = None,
        radius: Any = None,
        rotations: Any = None,
        angle: Any = None,
        distort_inside: Any = None,
        distort_outside: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("twirl", version="0.1", desc=desc, **kwargs)
        if rotations is not None and angle is not None:
            raise TypeError("specify either rotations or angle, not both")
        self._assign_given(
            center=center,
            radius=radius,
            rotations=rotations if rotations is not None else angle,
            distort_inside=distort_inside,
            distort_outside=distort_outside,
        )


class InsideOutLayer(Layer):
    """Apply Synfig's reciprocal/radial inside-out distortion."""

    origin = Param(Vector)

    def __init__(self, desc: str = "", *, origin: Any = None, **kwargs: Any):
        super().__init__("inside_out", version="0.1", desc=desc, **kwargs)
        self._assign_given(origin=origin)


class CurveWarpLayer(Layer):
    """Warp lower layers along a Synfig BLine curve.

    Native SIF names are ``perp_width`` and ``bline``; ``width`` and
    ``vertices`` are friendlier Python aliases and accepted XML aliases.
    """

    PARAM_ALIASES = {
        "width": "perp_width",
        "vertices": "bline",
    }

    origin = Param(Vector)
    perp_width = Param(Real)
    start_point = Param(Vector)
    end_point = Param(Vector)
    bline = Param(Spline)
    fast = Param(Boolean)

    @property
    def width(self) -> Property:
        return self.perp_width

    @width.setter
    def width(self, value: Any) -> None:
        self.perp_width = value

    @property
    def vertices(self) -> Property:
        return self.bline

    @vertices.setter
    def vertices(self, value: Any) -> None:
        self.bline = value

    def __init__(
        self,
        desc: str = "",
        *,
        origin: Any = None,
        perp_width: Any = None,
        width: Any = None,
        start_point: Any = None,
        end_point: Any = None,
        bline: Any = None,
        vertices: Any = None,
        fast: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("curve_warp", version="0.1", desc=desc, **kwargs)
        if perp_width is not None and width is not None:
            raise TypeError("specify either perp_width or width, not both")
        if bline is not None and vertices is not None:
            raise TypeError("specify either bline or vertices, not both")
        self._assign_given(
            origin=origin,
            perp_width=perp_width if perp_width is not None else width,
            start_point=start_point,
            end_point=end_point,
            bline=bline if bline is not None else vertices,
            fast=fast,
        )


class SpherizeLayer(Layer):
    """Spherize (or use a horizontal/vertical bar) to distort lower layers."""

    PARAM_ALIASES = {
        "percent": "amount",  # accepted by Synfig as a legacy spelling
        "position": "center",  # historical/UI spelling
    }

    center = Param(Vector)
    radius = Param(Real)
    amount = Param(Real)
    type = Param(Integer)
    clip = Param(Boolean)

    # These values and names mirror Synfig's native enum. The UI labels the
    # TYPE_DISTH option "Vertical Bar" and TYPE_DISTV "Horizontal Bar".
    TYPE_NORMAL = 0
    TYPE_DISTH = 1
    TYPE_DISTV = 2
    TYPE_SPHERIZE = TYPE_NORMAL
    TYPE_VERTICAL_BAR = TYPE_DISTH
    TYPE_HORIZONTAL_BAR = TYPE_DISTV

    @property
    def position(self) -> Property:
        """Alias for the native ``center`` parameter (UI label: Position)."""
        return self.center

    @position.setter
    def position(self, value: Any) -> None:
        self.center = value

    @property
    def distort_type(self) -> Property:
        """Alias for the native integer ``type`` parameter."""
        return self.type

    @distort_type.setter
    def distort_type(self, value: Any) -> None:
        self.type = value

    @property
    def percent(self) -> Property:
        """Legacy alias for the native ``amount`` parameter."""
        return self.amount

    @percent.setter
    def percent(self, value: Any) -> None:
        self.amount = value

    def __init__(
        self,
        desc: str = "",
        *,
        center: Any = None,
        position: Any = None,
        radius: Any = None,
        amount: Any = None,
        percent: Any = None,
        type: Any = None,
        distort_type: Any = None,
        clip: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("spherize", version="0.2", desc=desc, **kwargs)
        if center is not None and position is not None:
            raise TypeError("specify either center or position, not both")
        if amount is not None and percent is not None:
            raise TypeError("specify either amount or percent, not both")
        if type is not None and distort_type is not None:
            raise TypeError("specify either type or distort_type, not both")
        self._assign_given(
            center=center if center is not None else position,
            radius=radius,
            amount=amount if amount is not None else percent,
            type=type if type is not None else distort_type,
            clip=clip,
        )


class WarpLayer(Layer):
    """Map a source rectangle to four destination points (perspective warp)."""

    PARAM_ALIASES = {
        "source_tl": "src_tl",
        "source_br": "src_br",
        "source_top_left": "src_tl",
        "source_bottom_right": "src_br",
        "destination_tl": "dest_tl",
        "destination_tr": "dest_tr",
        "destination_br": "dest_br",
        "destination_bl": "dest_bl",
    }

    src_tl = Param(Vector)
    src_br = Param(Vector)
    dest_tl = Param(Vector)
    dest_tr = Param(Vector)
    dest_br = Param(Vector)
    dest_bl = Param(Vector)
    clip = Param(Boolean)
    horizon = Param(Real)

    @property
    def source_tl(self) -> Property:
        return self.src_tl

    @source_tl.setter
    def source_tl(self, value: Any) -> None:
        self.src_tl = value

    @property
    def source_br(self) -> Property:
        return self.src_br

    @source_br.setter
    def source_br(self, value: Any) -> None:
        self.src_br = value

    @property
    def source_top_left(self) -> Property:
        return self.src_tl

    @source_top_left.setter
    def source_top_left(self, value: Any) -> None:
        self.src_tl = value

    @property
    def source_bottom_right(self) -> Property:
        return self.src_br

    @source_bottom_right.setter
    def source_bottom_right(self, value: Any) -> None:
        self.src_br = value

    @property
    def destination_tl(self) -> Property:
        return self.dest_tl

    @destination_tl.setter
    def destination_tl(self, value: Any) -> None:
        self.dest_tl = value

    @property
    def destination_tr(self) -> Property:
        return self.dest_tr

    @destination_tr.setter
    def destination_tr(self, value: Any) -> None:
        self.dest_tr = value

    @property
    def destination_br(self) -> Property:
        return self.dest_br

    @destination_br.setter
    def destination_br(self, value: Any) -> None:
        self.dest_br = value

    @property
    def destination_bl(self) -> Property:
        return self.dest_bl

    @destination_bl.setter
    def destination_bl(self, value: Any) -> None:
        self.dest_bl = value

    def __init__(
        self,
        desc: str = "",
        *,
        src_tl: Any = None,
        src_br: Any = None,
        source_tl: Any = None,
        source_br: Any = None,
        source_top_left: Any = None,
        source_bottom_right: Any = None,
        dest_tl: Any = None,
        dest_tr: Any = None,
        dest_br: Any = None,
        dest_bl: Any = None,
        destination_tl: Any = None,
        destination_tr: Any = None,
        destination_br: Any = None,
        destination_bl: Any = None,
        clip: Any = None,
        horizon: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("warp", version="0.1", desc=desc, **kwargs)
        source_tl_values = [v for v in (src_tl, source_tl, source_top_left) if v is not None]
        source_br_values = [v for v in (src_br, source_br, source_bottom_right) if v is not None]
        dest_tl_values = [v for v in (dest_tl, destination_tl) if v is not None]
        dest_tr_values = [v for v in (dest_tr, destination_tr) if v is not None]
        dest_br_values = [v for v in (dest_br, destination_br) if v is not None]
        dest_bl_values = [v for v in (dest_bl, destination_bl) if v is not None]
        for names, label in (
            (source_tl_values, "source top-left"),
            (source_br_values, "source bottom-right"),
            (dest_tl_values, "destination top-left"),
            (dest_tr_values, "destination top-right"),
            (dest_br_values, "destination bottom-right"),
            (dest_bl_values, "destination bottom-left"),
        ):
            if len(names) > 1:
                raise TypeError(f"specify only one spelling for {label}")
        self._assign_given(
            src_tl=source_tl_values[0] if source_tl_values else None,
            src_br=source_br_values[0] if source_br_values else None,
            dest_tl=dest_tl_values[0] if dest_tl_values else None,
            dest_tr=dest_tr_values[0] if dest_tr_values else None,
            dest_br=dest_br_values[0] if dest_br_values else None,
            dest_bl=dest_bl_values[0] if dest_bl_values else None,
            clip=clip,
            horizon=horizon,
        )
PerspectiveLayer = WarpLayer


class ClampLayer(Layer):
    """Clamp rendered color/alpha components to a configurable range.

    Synfig categorizes this layer under Filters rather than Distortions, but
    it is included here alongside the requested distortion-related effects.
    """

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


__all__ = [
    "StretchLayer",
    "TwirlLayer",
    "InsideOutLayer",
    "CurveWarpLayer",
    "SpherizeLayer",
    "WarpLayer",
    "PerspectiveLayer",
    "ClampLayer",
]
