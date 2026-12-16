"""Synpyg: Python tools for creating and reading Synfig animation files."""

from .canvas import Canvas, CanvasKeyframe
from .timeutil import TimeBoundary
from .xmlio import (
    MissingLayerTypeError,
    SIFParseError,
    UnsupportedLayerError,
    UnsupportedValueError,
    load_sif,
    parse_sif,
    register_layer,
    registered_layers,
)
from .svg import SVGParseError, UnsupportedSVGElementError, load_svg, parse_svg

__all__ = [
    "Canvas",
    "CanvasKeyframe",
    "TimeBoundary",
    "MissingLayerTypeError",
    "SIFParseError",
    "UnsupportedLayerError",
    "UnsupportedValueError",
    "load_sif",
    "parse_sif",
    "register_layer",
    "registered_layers",
    "SVGParseError",
    "UnsupportedSVGElementError",
    "load_svg",
    "parse_svg",
]
