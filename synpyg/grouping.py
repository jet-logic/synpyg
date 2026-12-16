"""Shared layer-container behaviour for canvases and group layers."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

from .base import Base
from .timeutil import TimeValue, time_order_key

if TYPE_CHECKING:
    from .layer import Layer


def _animated_times(value, seen: set):
    """Yield waypoint times from an Animated value, following object Refs."""
    from .animated import Animated
    from .ref import Ref

    stack = [value]
    while stack:
        current = stack.pop()
        if isinstance(current, Ref):
            current = current.target
        if isinstance(current, Animated) and id(current) not in seen:
            seen.add(id(current))
            for waypoint in current.waypoints:
                if (time := waypoint.__dict__.get("time")) is not None:
                    yield time
                stack.append(waypoint.__dict__.get("value"))


def _times_under(root):
    """Yield every waypoint time of the params and nested layers below root."""
    from .layer import Layer

    seen: set = set()
    stack = [root]
    while stack:
        node = stack.pop()
        if isinstance(node, Layer):
            for _, prop in node._enum_params():
                yield from _animated_times(prop.value, seen)
        if isinstance(node, Grouping):
            stack.extend(node)


class Grouping(Base):
    """A tree-like container of Synfig layers."""

    def _insert_layer(self, before: Base | None, layer: Base) -> None:
        """Insert *layer* before the child *before*, or append it when None."""
        if before is None:
            self.append_child(layer)
        else:
            self.insert_before(before, layer)

    def enum_layer_type(self, kind: type):
        """Yield descendant layers that are instances of ``kind``.

        The traversal is depth-first in layer order. Matching group layers are
        yielded before searching their nested canvases.
        """
        from .layer import Layer

        stack = list(reversed(list(self)))
        while stack:
            layer = stack.pop()
            if isinstance(layer, Layer) and isinstance(layer, kind):
                yield layer
            if isinstance(layer, Grouping):
                stack.extend(reversed(list(layer)))

    def find_layer(
        self,
        index: int | str,
        kind: type[Layer],
        default: Layer | None = None,
    ) -> Layer:
        """Find a descendant layer by its zero-based index or description.

        String indexes match ``layer.desc`` exactly. If descriptions are not
        unique, the first matching layer in depth-first layer order is returned.
        """
        if isinstance(index, str):
            for layer in self.enum_layer_type(kind):
                if getattr(layer, "desc", None) == index:
                    return layer

            if default is not None:
                return default
            raise LookupError(f"no descendant <{kind.__name__}> with desc={index!r}")

        if isinstance(index, bool) or not isinstance(index, int):
            raise TypeError("index must be an integer or a description string")
        if index < 0:
            raise IndexError("index must be non-negative")

        for position, layer in enumerate(self.enum_layer_type(kind)):
            if position == index:
                return layer

        if default is not None:
            return default
        raise IndexError(f"no descendant <{kind.__name__}> at index {index}")

    def time_range(self) -> tuple[TimeValue, TimeValue] | None:
        """Return the earliest/latest waypoint time below this container.

        Symbolic SOT/EOT markers sort as the first/last timeline positions and
        remain symbolic in the returned range until a caller resolves them.
        """
        times = list(_times_under(self))
        if not times:
            return None
        return (
            min(times, key=time_order_key),
            max(times, key=time_order_key),
        )

    def add_import_image_layer(
        self,
        filename: str | os.PathLike[str],
        *args,
        before: Base | None = None,
        **kwargs,
    ):
        """Add a native Synfig import layer for an external image file.

        ``filename`` is stored as a path reference; it is not opened or copied
        by this method. Use :meth:`add_image_file` to route SVG documents to
        the editable SVG importer instead.
        """
        from .layer import ImportImageLayer

        layer = ImportImageLayer(*args, filename=filename, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_import_layer(
        self,
        filename: str | os.PathLike[str],
        *args,
        before: Base | None = None,
        **kwargs,
    ):
        """Alias for :meth:`add_import_image_layer`."""
        return self.add_import_image_layer(
            filename, *args, before=before, **kwargs
        )

    def add_image_file(
        self,
        filename: str | os.PathLike[str],
        *args,
        before: Base | None = None,
        fps: float = 24.0,
        **kwargs,
    ):
        """Import an image file, routing SVG paths to the vector importer.

        Files whose suffix is ``.svg`` (case-insensitive) are converted to an
        editable nested group through :meth:`add_svg`. Other paths create a
        native :class:`~synpyg.layer.ImportImageLayer` that references the
        external file. No file existence or format checks are performed here;
        Synfig's importer resolves the referenced image when rendering.

        The result is therefore a :class:`GroupLayer` for SVG input and an
        :class:`ImportImageLayer` for other image formats. Additional
        positional arguments are used as the layer/group description.
        """
        path = os.fspath(filename)
        if not isinstance(path, str):
            path = os.fsdecode(path)
        if Path(path).suffix.casefold() == ".svg":
            return self.add_svg(
                path, *args, before=before, fps=fps, **kwargs
            )
        return self.add_import_image_layer(
            path, *args, before=before, **kwargs
        )

    def add_solid_color_layer(self, *args, before: Base | None = None, **kwargs):
        from .layer import SolidColorLayer

        layer = SolidColorLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_sound_layer(
        self,
        filename: str | os.PathLike[str],
        *args,
        before: Base | None = None,
        **kwargs,
    ):
        """Add a Sound layer referencing an external audio file."""
        from .layer import SoundLayer

        layer = SoundLayer(*args, filename=filename, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_timeloop_layer(self, *args, before: Base | None = None, **kwargs):
        """Add a Time Loop layer using its native ``timeloop`` type."""
        from .times import TimeLoopLayer

        layer = TimeLoopLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_time_loop_layer(self, *args, before: Base | None = None, **kwargs):
        """Spelling alias for :meth:`add_timeloop_layer`."""
        return self.add_timeloop_layer(*args, before=before, **kwargs)

    def add_stroboscope_layer(self, *args, before: Base | None = None, **kwargs):
        """Add a Stroboscope layer."""
        from .times import StroboscopeLayer

        layer = StroboscopeLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_freetime_layer(self, *args, before: Base | None = None, **kwargs):
        """Add a Free Time layer controlled by an animatable time parameter."""
        from .times import FreeTimeLayer

        layer = FreeTimeLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_free_time_layer(self, *args, before: Base | None = None, **kwargs):
        """Spelling alias for :meth:`add_freetime_layer`."""
        return self.add_freetime_layer(*args, before=before, **kwargs)

    def add_bevel_layer(self, *args, before: Base | None = None, **kwargs):
        from .stylize import BevelLayer

        layer = BevelLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_shade_layer(self, *args, before: Base | None = None, **kwargs):
        from .stylize import ShadeLayer

        layer = ShadeLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_text_layer(self, *args, before: Base | None = None, **kwargs):
        from .layer import TextLayer

        layer = TextLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_star_layer(self, *args, before: Base | None = None, **kwargs):
        from .shapes import StarLayer

        layer = StarLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_polygon_layer(self, *args, before: Base | None = None, **kwargs):
        from .shapes import PolygonLayer

        layer = PolygonLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_circle_layer(self, *args, before: Base | None = None, **kwargs):
        from .shapes import CircleLayer

        layer = CircleLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_rectangle_layer(self, *args, before: Base | None = None, **kwargs):
        from .shapes import RectangleLayer

        layer = RectangleLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_filled_rectangle_layer(self, *args, before: Base | None = None, **kwargs):
        """Add a Synfig Filled Rectangle layer to this canvas or group."""
        from .shapes import FilledRectangleLayer

        layer = FilledRectangleLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_region_layer(self, *args, before: Base | None = None, **kwargs):
        from .shapes import RegionLayer

        layer = RegionLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_plant_layer(self, *args, before: Base | None = None, **kwargs):
        """Add a procedural Plant layer driven by a BLine spline."""
        from .shapes import PlantLayer

        layer = PlantLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_outline_layer(self, *args, before: Base | None = None, **kwargs):
        from .shapes import OutlineLayer

        layer = OutlineLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_advanced_outline_layer(self, *args, before: Base | None = None, **kwargs):
        from .shapes import AdvancedOutlineLayer

        layer = AdvancedOutlineLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_checker_board_layer(self, *args, before: Base | None = None, **kwargs):
        from .shapes import CheckerBoardLayer

        layer = CheckerBoardLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_checkerboard_layer(self, *args, before: Base | None = None, **kwargs):
        """Alias for :meth:`add_checker_board_layer`."""
        return self.add_checker_board_layer(*args, before=before, **kwargs)

    def add_group_layer(self, *args, before: Base | None = None, **kwargs):
        from .layer import GroupLayer

        layer = GroupLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_svg(
        self,
        source,
        *args,
        before: Base | None = None,
        fps: float = 24.0,
        **kwargs,
    ):
        """Import an SVG into a new nested group layer.

        ``source`` accepts the same inputs as :func:`synpyg.svg.parse_svg`:
        SVG text/bytes, a filesystem path, a file-like object, or an XML
        element. The imported document is kept in its own canvas, preserving
        its dimensions and view box. The returned value is the new
        :class:`~synpyg.layer.GroupLayer`.

        Positional arguments and keyword arguments other than ``before`` and
        ``fps`` are passed to :class:`~synpyg.layer.GroupLayer` (for example,
        the group's description).
        """
        from .svg import parse_svg

        if "canvas" in kwargs:
            raise TypeError(
                "add_svg creates its canvas from source; do not pass canvas"
            )
        canvas = parse_svg(source, fps=fps)
        return self.add_group_layer(
            *args, before=before, canvas=canvas, **kwargs
        )

    def add_linear_gradient_layer(self, *args, before: Base | None = None, **kwargs):
        from .gradients import LinearGradientLayer

        layer = LinearGradientLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_radial_gradient_layer(self, *args, before: Base | None = None, **kwargs):
        from .gradients import RadialGradientLayer

        layer = RadialGradientLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_conical_gradient_layer(self, *args, before: Base | None = None, **kwargs):
        from .gradients import ConicalGradientLayer

        layer = ConicalGradientLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_spiral_gradient_layer(self, *args, before: Base | None = None, **kwargs):
        from .gradients import SpiralGradientLayer

        layer = SpiralGradientLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_curve_gradient_layer(self, *args, before: Base | None = None, **kwargs):
        from .gradients import CurveGradientLayer

        layer = CurveGradientLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_noise_layer(self, *args, before: Base | None = None, **kwargs):
        from .gradients import NoiseGradientLayer

        layer = NoiseGradientLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_noise_gradient_layer(
        self, *args, before: Base | None = None, **kwargs
    ):
        """Alias for :meth:`add_noise_layer` (the native type is ``noise``)."""
        return self.add_noise_layer(*args, before=before, **kwargs)

    def add_motion_blur_layer(self, *args, before: Base | None = None, **kwargs):
        from .blurs import MotionBlurLayer

        layer = MotionBlurLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_blur_layer(self, *args, before: Base | None = None, **kwargs):
        from .blurs import BlurLayer

        layer = BlurLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_radial_blur_layer(self, *args, before: Base | None = None, **kwargs):
        from .blurs import RadialBlurLayer

        layer = RadialBlurLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_translate_layer(self, *args, before: Base | None = None, **kwargs):
        from .transforms import TranslateLayer

        layer = TranslateLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_rotate_layer(self, *args, before: Base | None = None, **kwargs):
        from .transforms import RotateLayer

        layer = RotateLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_zoom_layer(self, *args, before: Base | None = None, **kwargs):
        from .transforms import ZoomLayer

        layer = ZoomLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_scale_layer(self, *args, before: Base | None = None, **kwargs):
        """Alias for :meth:`add_zoom_layer` (the UI label is Scale)."""
        return self.add_zoom_layer(*args, before=before, **kwargs)

    def add_stretch_layer(self, *args, before: Base | None = None, **kwargs):
        from .transforms import StretchLayer

        layer = StretchLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_noise_distort_layer(self, *args, before: Base | None = None, **kwargs):
        """Add a procedural Noise Distort layer."""
        from .distortions import NoiseDistortLayer

        layer = NoiseDistortLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_xor_pattern_layer(self, *args, before: Base | None = None, **kwargs):
        """Add an XOR Pattern layer (native SIF type ``xor_pattern``)."""
        from .layer import XorPatternLayer

        layer = XorPatternLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_xorpattern_layer(self, *args, before: Base | None = None, **kwargs):
        """Spelling alias for :meth:`add_xor_pattern_layer`."""
        return self.add_xor_pattern_layer(*args, before=before, **kwargs)

    def add_twirl_layer(self, *args, before: Base | None = None, **kwargs):
        from .distortions import TwirlLayer

        layer = TwirlLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_inside_out_layer(self, *args, before: Base | None = None, **kwargs):
        from .distortions import InsideOutLayer

        layer = InsideOutLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_curve_warp_layer(self, *args, before: Base | None = None, **kwargs):
        from .distortions import CurveWarpLayer

        layer = CurveWarpLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_spherize_layer(self, *args, before: Base | None = None, **kwargs):
        from .distortions import SpherizeLayer

        layer = SpherizeLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_warp_layer(self, *args, before: Base | None = None, **kwargs):
        from .distortions import WarpLayer

        layer = WarpLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_perspective_layer(self, *args, before: Base | None = None, **kwargs):
        """Alias for :meth:`add_warp_layer` (the effect is perspective warp)."""
        return self.add_warp_layer(*args, before=before, **kwargs)

    def add_color_correct_layer(self, *args, before: Base | None = None, **kwargs):
        from .filters import ColorCorrectLayer

        layer = ColorCorrectLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_chroma_key_layer(self, *args, before: Base | None = None, **kwargs):
        from .filters import ChromaKeyLayer

        layer = ChromaKeyLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_luma_key_layer(self, *args, before: Base | None = None, **kwargs):
        from .filters import LumaKeyLayer

        layer = LumaKeyLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_halftone2_layer(self, *args, before: Base | None = None, **kwargs):
        from .filters import Halftone2Layer

        layer = Halftone2Layer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_halftone3_layer(self, *args, before: Base | None = None, **kwargs):
        from .filters import Halftone3Layer

        layer = Halftone3Layer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_clamp_layer(self, *args, before: Base | None = None, **kwargs):
        from .filters import ClampLayer

        layer = ClampLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_super_sample_layer(self, *args, before: Base | None = None, **kwargs):
        from .filters import SuperSampleLayer

        layer = SuperSampleLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_duplicate_layer(self, *args, before: Base | None = None, **kwargs):
        from .layer import DuplicateLayer

        layer = DuplicateLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_switch_layer(self, *args, before: Base | None = None, **kwargs):
        from .layer import SwitchLayer

        layer = SwitchLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_switch_group_layer(self, *args, before: Base | None = None, **kwargs):
        """Alias for :meth:`add_switch_layer`."""
        return self.add_switch_layer(*args, before=before, **kwargs)

    def add_filter_group_layer(self, *args, before: Base | None = None, **kwargs):
        from .layer import FilterGroupLayer

        layer = FilterGroupLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_mandelbrot_layer(self, *args, before: Base | None = None, **kwargs):
        from .fractals import MandelbrotLayer

        layer = MandelbrotLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_julia_layer(self, *args, before: Base | None = None, **kwargs):
        from .fractals import JuliaLayer

        layer = JuliaLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_metaballs_layer(self, *args, before: Base | None = None, **kwargs):
        from .fractals import MetaballsLayer

        layer = MetaballsLayer(*args, **kwargs)
        self._insert_layer(before, layer)
        return layer

    def add_external_canvas_layer(
        self, use: str, *args, before: Base | None = None, **kwargs
    ):
        """Compatibility helper; external canvases are now ordinary group layers."""
        from .canvas import Canvas

        return self.add_group_layer(
            *args, before=before, canvas=Canvas(use=use), **kwargs
        )
