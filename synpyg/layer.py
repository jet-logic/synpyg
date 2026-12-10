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
