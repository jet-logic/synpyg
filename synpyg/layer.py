import math
import os
from collections.abc import Iterable
from typing import Any

from .base import Base, Param, Property, WithXML, WithFields
from .canvas import Canvas
from .grouping import Grouping
from .ref import Ref
from .value import (
    Angle,
    Color,
    DashItemList,
    DynamicList,
    Gradient,
    Integer,
    Real,
    Time,
    Vector,
    Boolean,
    Spline,
    String,
    Transformation,
    WidthPointList,
)
from .attrs import BoolAttr, StringAttr


class Layer(WithFields, WithXML, Base):
    TAG = "layer"

    # XML attributes of <layer>
    layer_type = StringAttr(name="type", required=True)
    version = StringAttr(required=True)
    desc = StringAttr()
    active = BoolAttr(required=True)
    exclude_from_rendering = BoolAttr()
    group = StringAttr()

    # <param>s
    z_depth = Param(Real)
    amount = Param(Real)
    blend_method = Param(Integer)

    def __init__(
        self,
        type: str,
        version="0.1",
        desc=None,
        active=True,
        exclude_from_rendering=False,
        group=None,
    ):
        super().__init__()
        self.layer_type = type
        self.version = version
        if desc is not None:
            self.desc = desc
        self.active = active
        self.exclude_from_rendering = exclude_from_rendering
        if group is not None:
            self.group = group

    def to_xml_element(self, et):
        attrs = self._xml_attrs()
        attrs.update(self.__dict__.get("_extra_xml_attrs", {}))
        element = et.Element("layer", attrs)
        for _, prop in self._enum_params():
            if prop.has_value or prop.__dict__.get("_empty_xml_element") is not None:
                element.append(prop.to_xml_element(et))
        return element


class ImportImageLayer(Layer):
    """Reference an external image file using Synfig's native import layer.

    The renderer resolves ``filename`` using Synfig's importer system. The
    layer stores image bounds and import settings, but does not read the file
    or infer its dimensions when constructed.
    """

    tl = Param(Vector)
    br = Param(Vector)
    interpolation = Param(Integer)
    gamma_adjust = Param(Real)
    filename = Param(String)
    time_offset = Param(Time)

    @property
    def top_left(self) -> Property:
        """Friendly alias for Synfig's native ``tl`` parameter."""
        return self.tl

    @top_left.setter
    def top_left(self, value: Any) -> None:
        self.tl = value

    @property
    def bottom_right(self) -> Property:
        """Friendly alias for Synfig's native ``br`` parameter."""
        return self.br

    @bottom_right.setter
    def bottom_right(self, value: Any) -> None:
        self.br = value

    @property
    def gamma_adjustment(self) -> Property:
        """Friendly alias for Synfig's native ``gamma_adjust`` parameter."""
        return self.gamma_adjust

    @gamma_adjustment.setter
    def gamma_adjustment(self, value: Any) -> None:
        self.gamma_adjust = value

    def __setattr__(self, key: str, value: Any) -> None:
        if key == "filename" and not isinstance(value, str):
            try:
                value = os.fsdecode(os.fspath(value))
            except TypeError:
                raise TypeError(
                    "filename must be a string or path-like object"
                ) from None
        super().__setattr__(key, value)

    def __init__(
        self,
        desc: str = "",
        *,
        filename: str | os.PathLike[str] | None = None,
        tl: Any = None,
        br: Any = None,
        top_left: Any = None,
        bottom_right: Any = None,
        interpolation: int | None = None,
        gamma_adjust: float | None = None,
        gamma_adjustment: float | None = None,
        time_offset: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("import", version="0.1", desc=desc, **kwargs)
        if tl is not None and top_left is not None:
            raise TypeError("specify either tl or top_left, not both")
        if br is not None and bottom_right is not None:
            raise TypeError("specify either br or bottom_right, not both")
        if gamma_adjust is not None and gamma_adjustment is not None:
            raise TypeError(
                "specify either gamma_adjust or gamma_adjustment, not both"
            )
        if filename is not None:
            self.filename = filename
        self._assign_given(
            tl=tl if tl is not None else top_left,
            br=br if br is not None else bottom_right,
            interpolation=interpolation,
            gamma_adjust=(
                gamma_adjust if gamma_adjust is not None else gamma_adjustment
            ),
            time_offset=time_offset,
        )


# Short compatibility spelling for callers that prefer the native layer name.
ImportLayer = ImportImageLayer


class SolidColorLayer(Layer):
    color = Param(Color)

    def __init__(self, desc="", **kwargs):
        super().__init__("solid_color", version="0.1", desc=desc, **kwargs)

class TextLayer(Layer):
    """Synfig's FreeType text layer.

    Integer-valued style, weight, and direction parameters use Synfig's
    native enum values. ``pos`` is accepted as a legacy XML alias for
    ``origin`` when loading older SIF files.
    """

    PARAM_ALIASES = {"pos": "origin"}

    text = Param(String)
    color = Param(Color)
    family = Param(String)
    style = Param(Integer)
    weight = Param(Integer)
    direction = Param(Integer)
    compress = Param(Real)
    vcompress = Param(Real)
    size = Param(Vector)
    orient = Param(Vector)
    origin = Param(Vector)
    use_kerning = Param(Boolean)
    grid_fit = Param(Boolean)
    invert = Param(Boolean)
    # Hidden legacy/internal parameter retained by Synfig's text layer.
    font = Param(String)

    STYLE_NORMAL = 0
    STYLE_OBLIQUE = 1
    STYLE_ITALIC = 2

    WEIGHT_THIN = 100
    WEIGHT_ULTRALIGHT = 200
    WEIGHT_LIGHT = 300
    WEIGHT_SEMILIGHT = 350
    WEIGHT_BOOK = 380
    WEIGHT_NORMAL = 400
    WEIGHT_MEDIUM = 500
    WEIGHT_SEMIBOLD = 600
    WEIGHT_BOLD = 700
    WEIGHT_ULTRABOLD = 800
    WEIGHT_HEAVY = 900
    WEIGHT_ULTRAHEAVY = 1000

    DIRECTION_AUTO = 0
    DIRECTION_LTR = 1
    DIRECTION_RTL = 2

    def __init__(self, desc="", *, text: str | None = None, **kwargs):
        super().__init__("text", version="0.5", desc=desc, **kwargs)
        if text is not None:
            self.text = text


class CircleLayer(Layer):
    color = Param(Color)
    radius = Param(Real)
    feather = Param(Real)
    origin = Param(Vector)
    invert = Param(Boolean)
    falloff = Param(Integer)
    type = Param(Integer)

    def __init__(self, desc="", **kwargs):
        super().__init__("circle", version="0.1", desc=desc, **kwargs)


class RectangleLayer(Layer):
    """Synfig rectangle primitive."""

    color = Param(Color)
    point1 = Param(Vector)
    point2 = Param(Vector)
    expand = Param(Real)
    invert = Param(Boolean)

    def __init__(self, desc="", **kwargs):
        super().__init__("rectangle", version="0.1", desc=desc, **kwargs)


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
    """Filled star shape (also supports regular 2N-sided polygons).

    Synfig's native XML names the outer and inner radii ``radius1`` and
    ``radius2``. The ``outer_radius`` and ``inner_radius`` properties are
    friendlier Python aliases for those same parameters.
    """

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
    """Filled polygon defined by an ordered list of relative vector points.

    Synfig marks this layer deprecated in favor of :class:`RegionLayer`, but
    it remains useful for reading and writing existing SIF files.
    """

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
        """The vector-list parameter (a ``Property`` wrapping DynamicList)."""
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
        super().__init__("outline", version="0.1", desc=desc, **kwargs)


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


class MotionBlurLayer(Layer):
    """
    A Synfig Motion Blur layer with all standard parameters.
    """

    aperture = Param(Time)
    subsamples_factor = Param(Real)
    subsampling_type = Param(Integer)
    subsample_start = Param(Real)
    subsample_end = Param(Real)

    def __init__(self, desc="", **kwargs):
        super().__init__("motion_blur", version="0.1", desc=desc, **kwargs)


class TranslateLayer(Layer):
    """Translate the rendering of all lower layers by an offset vector.

    Synfig stores the translation in the native ``origin`` parameter. The
    ``offset`` property is a Python-friendly alias for that same parameter.
    """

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
    """Rotate all lower layers around ``origin`` by an angle in degrees."""

    origin = Param(Vector)
    amount = Param(Angle)

    @property
    def angle(self) -> Property:
        """The rotation amount in degrees (alias for Synfig's ``amount``)."""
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
        self._assign_given(
            origin=origin,
            amount=amount if amount is not None else angle,
        )


class ZoomLayer(Layer):
    """Uniformly scale lower layers around ``center``.

    Synfig's native ``amount`` is the natural logarithm of the linear scale
    factor. For example, a 2x zoom stores ``log(2)``. Use ``factor`` or
    ``scale`` to work with an ordinary multiplicative scale factor; use
    ``amount`` when reading/writing the native SIF parameter directly.

    Older SIF documentation and files may call ``center`` ``origin``; that
    spelling is accepted while parsing and as a Python constructor/property
    alias, but serialization always uses the current native name ``center``.
    """

    PARAM_ALIASES = {"origin": "center"}

    amount = Param(Real)
    center = Param(Vector)

    @property
    def origin(self) -> Property:
        """Compatibility alias for Synfig's native ``center`` parameter."""
        return self.center

    @origin.setter
    def origin(self, value: Any) -> None:
        self.center = value

    @property
    def factor(self) -> float:
        """Return the linear scale factor represented by native ``amount``."""
        value = self.amount.value
        if value is None:
            return 1.0  # Synfig's default amount is zero, i.e. exp(0) == 1.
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
        """Alias for ``factor`` using the usual scale terminology."""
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
        self._assign_given(
            amount=amount,
            center=center if center is not None else origin,
        )
        if linear_scale is not None:
            self.factor = linear_scale


# The UI calls the native ``zoom`` layer "Scale". Keep both class spellings
# available without changing the SIF layer type or native parameter encoding.
ScaleLayer = ZoomLayer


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


class GroupLayer(Layer, Grouping):
    origin = Param(Vector)
    transformation = Param(Transformation)
    speed = Param(Real)
    zoom = Param(Real)
    time_offset = Param(Time)
    lock_selection = Param(Boolean)
    focus = Param(Vector)
    outline_grow = Param(Real)
    z_range = Param(Boolean)
    z_range_position = Param(Real)
    z_range_depth = Param(Real)
    z_range_blur = Param(Real)
    canvas = Param(Canvas)

    def __init__(self, desc="", *, canvas=None, **kwargs):
        super().__init__("group", version="0.1", desc=desc, **kwargs)
        self.canvas = Canvas() if canvas is None else canvas

    def _canvas_value(self) -> Canvas:
        value = self.canvas.value
        if isinstance(value, Ref):
            raise TypeError("an externally referenced group canvas has no editable local layer tree")
        if not isinstance(value, Canvas):
            raise TypeError("GroupLayer.canvas must contain a Canvas or Ref")
        return value

    # Keep the established Grouping API, but make the Canvas value the actual
    # owner of the child layers instead of maintaining a second child list.
    def __iter__(self):
        value = self.canvas.value
        if isinstance(value, Ref):
            return iter(())
        return iter(self._canvas_value())

    def insert_before(self, which, *nodes):
        return self._canvas_value().insert_before(which, *nodes)

    def append_child(self, *nodes):
        return self._canvas_value().append_child(*nodes)

    def first_child(self):
        return self._canvas_value().first_child()

    def last_child(self):
        return self._canvas_value().last_child()

    def remove_children(self):
        return self._canvas_value().remove_children()

    def children(self):
        return iter(self)


# Synfig registers the PasteCanvas name as an alias for its group layer.
PasteCanvasLayer = GroupLayer
