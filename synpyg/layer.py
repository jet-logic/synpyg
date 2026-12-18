import os
from typing import Any

from .base import Base, Param, Property, WithXML, WithFields
from .canvas import Canvas
from .grouping import Grouping
from .ref import Ref
from .value import Color, Integer, Real, Time, Vector, Boolean, String, Transformation
from .attrs import BoolAttr, StringAttr
from .valuenode import DuplicateIndex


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
            if (
                prop.has_value
                or prop.__dict__.get("_empty_xml_element") is not None
                or prop.__dict__.get("_raw_xml_element") is not None
            ):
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




class SoundLayer(Layer):
    """Reference an external audio file in the canvas timeline.

    Synfig's Sound layer is not a rendered image layer; audio playback is
    handled by Synfig's sound support and can be mixed/rendered separately.
    """

    filename = Param(String)
    delay = Param(Time)
    volume = Param(Real)

    @property
    def file_path(self) -> Property:
        """Friendly alias for the native ``filename`` parameter."""
        return self.filename

    @file_path.setter
    def file_path(self, value: Any) -> None:
        self.filename = value

    def __setattr__(self, key: str, value: Any) -> None:
        if key == "filename" and value is not None and not isinstance(value, str):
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
        file_path: str | os.PathLike[str] | None = None,
        delay: Any = None,
        volume: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("sound", version="0.1", desc=desc, **kwargs)
        if filename is not None and file_path is not None:
            raise TypeError("specify either filename or file_path, not both")
        self._assign_given(
            filename=filename if filename is not None else file_path,
            delay=delay,
            volume=volume,
        )


class XorPatternLayer(Layer):
    """Generate Synfig's repeating XOR pattern (native type ``xor_pattern``)."""

    PARAM_ALIASES = {"offset": "origin"}

    origin = Param(Vector)
    size = Param(Vector)

    @property
    def offset(self) -> Property:
        """Alias for the native ``origin`` parameter."""
        return self.origin

    @offset.setter
    def offset(self, value: Any) -> None:
        self.origin = value

    def __init__(
        self,
        desc: str = "",
        *,
        origin: Any = None,
        offset: Any = None,
        size: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__("xor_pattern", version="0.1", desc=desc, **kwargs)
        if origin is not None and offset is not None:
            raise TypeError("specify either origin or offset, not both")
        self._assign_given(
            origin=origin if origin is not None else offset,
            size=size,
        )


# Capitalization alias for callers who prefer the original acronym.
XORPatternLayer = XorPatternLayer


class DuplicateLayer(Layer):
    """Duplicate the layers below this layer using a native index ValueNode."""

    index = Param(DuplicateIndex)

    def __init__(
        self,
        desc: str = "",
        *,
        index: Any = None,
        start: Any = 0.0,
        end: Any = 3.0,
        step: Any = 1.0,
        **kwargs: Any,
    ) -> None:
        super().__init__("duplicate", version="0.1", desc=desc, **kwargs)
        if index is not None and (start, end, step) != (0.0, 3.0, 1.0):
            raise TypeError("specify either index or start/end/step, not both")
        self.index = index if index is not None else DuplicateIndex(start, end, step)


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

    def prepend_child(self, *nodes):
        return self._canvas_value().prepend_child(*nodes)

    def insert_after(self, reference, *nodes):
        return self._canvas_value().insert_after(reference, *nodes)

    def remove_child(self, child):
        return self._canvas_value().remove_child(child)

    def replace_child(self, new, old):
        return self._canvas_value().replace_child(new, old)

    def remove_children(self):
        return self._canvas_value().remove_children()

    def children(self):
        return iter(self)

    def _iter_children(self):
        # The child layers belong to the Canvas value, which copies and
        # pickles them itself; this node's own sibling chain stays empty.
        return iter(())


# Synfig registers the PasteCanvas name as an alias for its group layer.
PasteCanvasLayer = GroupLayer


class SwitchLayer(GroupLayer):
    """A nested canvas that displays the child layer with a selected name."""

    layer_name = Param(String)
    layer_depth = Param(Integer)

    @property
    def active_layer_name(self) -> Property:
        return self.layer_name

    @active_layer_name.setter
    def active_layer_name(self, value: Any) -> None:
        self.layer_name = value

    @property
    def active_layer_depth(self) -> Property:
        return self.layer_depth

    @active_layer_depth.setter
    def active_layer_depth(self, value: Any) -> None:
        self.layer_depth = value

    def __init__(
        self,
        desc: str = "",
        *,
        canvas: Canvas | None = None,
        layer_name: str | None = None,
        layer_depth: int | None = None,
        active_layer_name: str | None = None,
        active_layer_depth: int | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(desc, canvas=canvas, **kwargs)
        self.layer_type = "switch"
        self.version = "0.0"
        if layer_name is not None and active_layer_name is not None:
            raise TypeError("specify either layer_name or active_layer_name, not both")
        if layer_depth is not None and active_layer_depth is not None:
            raise TypeError("specify either layer_depth or active_layer_depth, not both")
        self._assign_given(
            layer_name=(layer_name if layer_name is not None else active_layer_name),
            layer_depth=(layer_depth if layer_depth is not None else active_layer_depth),
        )


SwitchGroupLayer = SwitchLayer


class FilterGroupLayer(GroupLayer):
    """A paste-canvas container that combines child filters as one effect."""

    def __init__(
        self,
        desc: str = "",
        *,
        canvas: Canvas | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(desc, canvas=canvas, **kwargs)
        self.layer_type = "filter_group"
        self.version = "0.1"

# Concrete layer classes live in category modules. These lazy exports keep
# historical imports such as ``from synpyg.layer import CircleLayer`` working.
_CATEGORY_EXPORTS = {
    "shapes": {
        "CircleLayer", "RectangleLayer", "FilledRectangleLayer", "StarLayer", "PolygonLayer",
        "RegionLayer", "OutlineLayer", "AdvancedOutlineLayer",
        "CheckerBoardLayer", "CheckerboardLayer", "PlantLayer",
    },
    "transforms": {
        "TranslateLayer", "RotateLayer", "ZoomLayer", "ScaleLayer", "StretchLayer",
    },
    "blurs": {"MotionBlurLayer", "BlurLayer", "RadialBlurLayer"},
    "filters": {
        "ColorCorrectLayer", "ChromaKeyLayer", "LumaKeyLayer",
        "Halftone2Layer", "Halftone3Layer", "ClampLayer", "SuperSampleLayer",
    },
    "fractals": {"MandelbrotLayer", "JuliaLayer", "MetaballsLayer"},
    "gradients": {
        "_GradientLayer", "LinearGradientLayer", "RadialGradientLayer",
        "ConicalGradientLayer", "SpiralGradientLayer", "CurveGradientLayer",
        "NoiseGradientLayer", "NoiseLayer",
    },
    "stylize": {"BevelLayer", "ShadeLayer"},
    "distortions": {
        "TwirlLayer", "InsideOutLayer", "CurveWarpLayer", "SpherizeLayer",
        "WarpLayer", "PerspectiveLayer", "NoiseDistortLayer",
    },
}
_EXPORT_TO_MODULE = {
    name: module
    for module, names in _CATEGORY_EXPORTS.items()
    for name in names
}


def __getattr__(name: str):
    module = _EXPORT_TO_MODULE.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from importlib import import_module

    return getattr(import_module(f".{module}", __package__), name)


def __dir__():
    return sorted(set(globals()) | set(_EXPORT_TO_MODULE))


__all__ = [
    "Layer", "ImportImageLayer", "ImportLayer", "SoundLayer", "DuplicateLayer",
    "SolidColorLayer", "TextLayer", "GroupLayer", "PasteCanvasLayer",
    "SwitchLayer", "SwitchGroupLayer", "FilterGroupLayer",
    "XorPatternLayer", "XORPatternLayer",
    *sorted(set(_EXPORT_TO_MODULE)),
]
