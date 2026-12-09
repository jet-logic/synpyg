"""Import a useful, well-defined subset of SVG into Synpyg canvases.

The importer supports SVG paths (M/L/H/V/C/S/Q/T/A/Z), rectangles,
rounded rectangles, circles, ellipses, lines, polylines and polygons. Solid
fills and strokes, basic inherited presentation styles, and affine transforms
are converted to Synfig region/outline layers. CSS stylesheets, gradients,
clipping, text, and embedded images are not currently supported. Multiple
filled subpaths are imported as separate regions, so SVG hole rules are not
preserved. Non-uniform transforms approximate stroke width with a single
scalar width; group opacity is applied to each generated shape.
"""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field
from typing import Any
from xml.etree import ElementTree as ET

from ..canvas import Canvas
from ..value import Color, Spline, SplinePoint


class SVGParseError(ValueError):
    """Base exception raised while reading or converting an SVG document."""


class UnsupportedSVGElementError(SVGParseError):
    """The SVG contains a drawable element or feature not yet supported."""


_NUMBER = r"[+-]?(?:(?:\d+(?:\.\d*)?)|(?:\.\d+))(?:[eE][+-]?\d+)?"
_NUMBER_RE = re.compile(_NUMBER)
_PATH_TOKEN_RE = re.compile(rf"[AaCcHhLlMmQqSsTtVvZz]|{_NUMBER}")
_TRANSFORM_RE = re.compile(r"([A-Za-z]+)\s*\(([^)]*)\)")

# Matrix (a, b, c, d, e, f), with x'=a*x+c*y+e and y'=b*x+d*y+f.
_IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
_KAPPA = 0.5522847498307936


@dataclass
class _Subpath:
    points: list[tuple[float, float]] = field(default_factory=list)
    incoming: list[tuple[float, float] | None] = field(default_factory=list)
    outgoing: list[tuple[float, float] | None] = field(default_factory=list)
    closed: bool = False

    def move_to(self, point: tuple[float, float]) -> None:
        self.points.append(point)
        self.incoming.append(None)
        self.outgoing.append(None)

    def line_to(self, point: tuple[float, float]) -> None:
        if not self.points:
            self.move_to(point)
            return
        self.outgoing[-1] = (0.0, 0.0)
        self.points.append(point)
        self.incoming.append((0.0, 0.0))
        self.outgoing.append(None)

    def cubic_to(
        self,
        control1: tuple[float, float],
        control2: tuple[float, float],
        point: tuple[float, float],
    ) -> None:
        if not self.points:
            self.move_to(point)
            return
        start = self.points[-1]
        self.outgoing[-1] = (control1[0] - start[0], control1[1] - start[1])
        self.points.append(point)
        self.incoming.append((control2[0] - point[0], control2[1] - point[1]))
        self.outgoing.append(None)

    def close(self) -> None:
        if len(self.points) > 1:
            if self.points[-1] == self.points[0]:
                # A final cubic may already end at the moveto coordinate.
                # Fold that endpoint into the first vertex so the loop has no
                # duplicate vertex and retains the cubic's incoming handle.
                self.incoming[0] = self.incoming[-1]
                self.points.pop()
                self.incoming.pop()
                self.outgoing.pop()
            else:
                self.outgoing[-1] = (0.0, 0.0)
                self.incoming[0] = (0.0, 0.0)
            self.closed = True

    def to_spline(self, matrix, *, loop: bool | None = None) -> Spline:
        points = []
        a, b, c, d, _, _ = matrix
        is_loop = self.closed if loop is None else loop
        vertices = list(zip(self.points, self.incoming, self.outgoing))
        if is_loop and len(vertices) > 1 and vertices[-1][0] == vertices[0][0] and not self.closed:
            first_vertex, _, first_outgoing = vertices[0]
            _, last_incoming, _ = vertices.pop()
            vertices[0] = (first_vertex, last_incoming, first_outgoing)

        def point(p):
            x, y = _apply(matrix, p)
            return (x, -y)

        def tangent(v):
            if v is None:
                return (0.0, 0.0)
            x, y = v
            return (a * x + c * y, -(b * x + d * y))

        for vertex, incoming, outgoing in vertices:
            # Synfig's t1 is the incoming handle. Its t2 is the outgoing
            # handle with its direction reversed, as required by the SIF
            # BLine-point convention. Both are offsets from the vertex.
            outgoing_handle = tangent(outgoing)
            points.append(
                SplinePoint(
                    point(vertex),
                    tangent(incoming),
                    (-outgoing_handle[0], -outgoing_handle[1]),
                )
            )
        return Spline(points, loop=is_loop)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _parse_xml(source: Any) -> ET.Element:
    try:
        if isinstance(source, ET.Element):
            root = source
        elif isinstance(source, ET.ElementTree):
            root = source.getroot()
        else:
            if isinstance(source, str) and source.lstrip("\ufeff \t\r\n").startswith("<"):
                raw = source
            elif isinstance(source, (str, os.PathLike)):
                raw = os.fspath(source)
                with open(raw, "rb") as stream:
                    raw = stream.read()
            elif isinstance(source, bytes):
                raw = source
            elif hasattr(source, "read"):
                raw = source.read()
            else:
                raise TypeError(
                    "source must be SVG text/bytes, a path, a file-like object, "
                    "or an Element/ElementTree"
                )

            if isinstance(raw, bytes):
                encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
                probe = raw.decode(encoding, errors="ignore")
            else:
                probe = raw.lstrip("\ufeff") if isinstance(raw, str) else raw
            if isinstance(probe, str) and re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", probe, re.I):
                raise ValueError("DOCTYPE and ENTITY declarations are not supported")
            root = ET.fromstring(raw)
    except (ET.ParseError, OSError, TypeError, ValueError) as exc:
        if isinstance(exc, SVGParseError):
            raise
        raise SVGParseError(f"could not read SVG: {exc}") from exc

    if _local_name(root.tag) != "svg":
        raise SVGParseError(f"document root must be <svg>, got <{_local_name(root.tag)}>")
    return root


def _length(value: str | None, *, axis: str = "x", viewport=(0.0, 0.0, 300.0, 150.0), default=None) -> float:
    if value is None:
        if default is None:
            raise SVGParseError(f"missing SVG {axis} length")
        return float(default)
    text = value.strip()
    if not text:
        if default is None:
            raise SVGParseError(f"empty SVG {axis} length")
        return float(default)
    match = re.fullmatch(rf"\s*({_NUMBER})\s*([A-Za-z%]*)\s*", text)
    if not match:
        raise SVGParseError(f"invalid SVG length {value!r}")
    number = float(match.group(1))
    unit = match.group(2).lower()
    if not math.isfinite(number):
        raise SVGParseError(f"non-finite SVG length {value!r}")
    min_x, min_y, width, height = viewport
    if unit in ("", "px"):
        return number
    if unit == "%":
        if axis == "x":
            return min_x + number * width / 100.0
        if axis == "y":
            return min_y + number * height / 100.0
        return number * (height if axis == "height" else width) / 100.0
    factors = {
        "in": 96.0,
        "cm": 96.0 / 2.54,
        "mm": 96.0 / 25.4,
        "q": 96.0 / 101.6,
        "pt": 96.0 / 72.0,
        "pc": 16.0,
    }
    if unit not in factors:
        raise SVGParseError(f"unsupported SVG length unit {unit!r}")
    return number * factors[unit]


def _opacity(value: str | None, default=1.0) -> float:
    if value is None:
        return default
    text = value.strip()
    try:
        result = float(text[:-1]) / 100.0 if text.endswith("%") else float(text)
    except ValueError as exc:
        raise SVGParseError(f"invalid opacity {value!r}") from exc
    if not math.isfinite(result):
        raise SVGParseError(f"invalid opacity {value!r}")
    return min(1.0, max(0.0, result))


def _style(element: ET.Element, parent: dict[str, str]) -> dict[str, str]:
    result = dict(parent)
    for name in (
        "fill", "fill-opacity", "fill-rule", "stroke", "stroke-width",
        "stroke-opacity", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit",
        "stroke-dasharray", "stroke-dashoffset", "color", "display", "visibility",
        "clip-path", "mask", "filter", "marker-start", "marker-mid", "marker-end",
        "vector-effect",
    ):
        if name in element.attrib:
            result[name] = element.attrib[name].strip()
    inline = element.get("style", "")
    for declaration in inline.split(";"):
        if ":" not in declaration:
            continue
        name, value = declaration.split(":", 1)
        name = name.strip().lower()
        if name:
            result[name] = value.strip().removesuffix("!important").strip()
    return result


def _color(value: str, opacity: float, current_color: str) -> Color | None:
    text = value.strip().lower()
    if text == "none":
        return None
    if text == "currentcolor":
        text = current_color.strip().lower()
    if text.startswith("url("):
        raise UnsupportedSVGElementError("SVG gradient/pattern paints are not supported yet")

    rgba = None
    if text.startswith("#"):
        raw = text[1:]
        if len(raw) in (3, 4):
            raw = "".join(ch * 2 for ch in raw)
        if len(raw) not in (6, 8) or not re.fullmatch(r"[0-9a-f]+", raw):
            raise SVGParseError(f"invalid SVG color {value!r}")
        values = [int(raw[i:i + 2], 16) / 255.0 for i in range(0, len(raw), 2)]
        rgba = tuple(values + ([1.0] if len(values) == 3 else []))
    elif text in _NAMED_COLORS:
        rgba = _NAMED_COLORS[text]
    elif text == "transparent":
        rgba = (0.0, 0.0, 0.0, 0.0)
    else:
        fn = re.fullmatch(r"(rgba?|hsla?)\((.*)\)", text)
        if not fn:
            raise SVGParseError(f"unsupported SVG color {value!r}")
        mode, body = fn.groups()
        tokens = re.split(r"\s*,\s*|\s+", body.strip().replace("/", " "))
        tokens = [token for token in tokens if token]
        if len(tokens) not in (3, 4):
            raise SVGParseError(f"invalid SVG color {value!r}")
        alpha = _opacity(tokens[3]) if len(tokens) == 4 else 1.0
        if mode.startswith("rgb"):
            channels = []
            for token in tokens[:3]:
                channels.append(
                    float(token[:-1]) / 100.0 if token.endswith("%") else float(token) / 255.0
                )
            rgba = (*[min(1.0, max(0.0, x)) for x in channels], alpha)
        else:
            import colorsys
            hue = float(tokens[0].removesuffix("deg")) % 360.0 / 360.0
            sat = float(tokens[1].removesuffix("%")) / 100.0
            light = float(tokens[2].removesuffix("%")) / 100.0
            rgba = (*colorsys.hls_to_rgb(hue, light, sat), alpha)

    return Color((rgba[0], rgba[1], rgba[2], rgba[3] * opacity))


_NAMED_COLORS = {
    "black": (0.0, 0.0, 0.0, 1.0), "white": (1.0, 1.0, 1.0, 1.0),
    "red": (1.0, 0.0, 0.0, 1.0), "green": (0.0, 0.5019607843, 0.0, 1.0),
    "blue": (0.0, 0.0, 1.0, 1.0), "lime": (0.0, 1.0, 0.0, 1.0),
    "yellow": (1.0, 1.0, 0.0, 1.0), "cyan": (0.0, 1.0, 1.0, 1.0),
    "aqua": (0.0, 1.0, 1.0, 1.0), "magenta": (1.0, 0.0, 1.0, 1.0),
    "fuchsia": (1.0, 0.0, 1.0, 1.0), "gray": (0.5019607843, 0.5019607843, 0.5019607843, 1.0),
    "grey": (0.5019607843, 0.5019607843, 0.5019607843, 1.0), "silver": (0.7529411765, 0.7529411765, 0.7529411765, 1.0),
    "maroon": (0.5019607843, 0.0, 0.0, 1.0), "olive": (0.5019607843, 0.5019607843, 0.0, 1.0),
    "purple": (0.5019607843, 0.0, 0.5019607843, 1.0), "teal": (0.0, 0.5019607843, 0.5019607843, 1.0),
    "navy": (0.0, 0.0, 0.5019607843, 1.0), "orange": (1.0, 0.6470588235, 0.0, 1.0),
    "pink": (1.0, 0.7529411765, 0.7960784314, 1.0), "brown": (0.6470588235, 0.1647058824, 0.1647058824, 1.0),
}


def _matrix_multiply(left, right):
    a, b, c, d, e, f = left
    g, h, i, j, k, l = right
    return (
        a * g + c * h, b * g + d * h,
        a * i + c * j, b * i + d * j,
        a * k + c * l + e, b * k + d * l + f,
    )


def _apply(matrix, point):
    a, b, c, d, e, f = matrix
    x, y = point
    return (a * x + c * y + e, b * x + d * y + f)


def _transform(text: str | None):
    if not text:
        return _IDENTITY
    matrix = _IDENTITY
    position = 0
    for match in _TRANSFORM_RE.finditer(text):
        if text[position:match.start()].strip(" ,\t\r\n"):
            raise SVGParseError(f"invalid SVG transform {text!r}")
        position = match.end()
        name = match.group(1)
        args = _numbers(match.group(2))
        if name == "matrix" and len(args) == 6:
            operation = tuple(args)
        elif name == "translate" and len(args) in (1, 2):
            operation = (1, 0, 0, 1, args[0], args[1] if len(args) == 2 else 0)
        elif name == "scale" and len(args) in (1, 2):
            operation = (args[0], 0, 0, args[-1], 0, 0)
        elif name == "rotate" and len(args) in (1, 3):
            angle = math.radians(args[0])
            cosine, sine = math.cos(angle), math.sin(angle)
            rotation = (cosine, sine, -sine, cosine, 0, 0)
            if len(args) == 3:
                cx, cy = args[1:]
                operation = _matrix_multiply(
                    _matrix_multiply((1, 0, 0, 1, cx, cy), rotation),
                    (1, 0, 0, 1, -cx, -cy),
                )
            else:
                operation = rotation
        elif name in ("skewX", "skewY") and len(args) == 1:
            tangent = math.tan(math.radians(args[0]))
            operation = (1, 0, tangent, 1, 0, 0) if name == "skewX" else (1, tangent, 0, 1, 0, 0)
        else:
            raise SVGParseError(f"unsupported or malformed SVG transform {name}({match.group(2)})")
        matrix = _matrix_multiply(matrix, operation)
    if text[position:].strip(" ,\t\r\n"):
        raise SVGParseError(f"invalid SVG transform {text!r}")
    return matrix


def _numbers(text: str) -> list[float]:
    values = []
    position = 0
    while position < len(text):
        while position < len(text) and text[position] in " ,\t\r\n":
            position += 1
        if position == len(text):
            break
        match = _NUMBER_RE.match(text, position)
        if not match:
            raise SVGParseError(f"invalid SVG number list {text!r}")
        value = float(match.group())
        if not math.isfinite(value):
            raise SVGParseError(f"non-finite SVG number in {text!r}")
        values.append(value)
        position = match.end()
    return values


def _tokens_path(data: str) -> list[str]:
    tokens = []
    position = 0
    while position < len(data):
        while position < len(data) and data[position] in " ,\t\r\n":
            position += 1
        if position == len(data):
            break
        match = _PATH_TOKEN_RE.match(data, position)
        if not match:
            raise SVGParseError(f"invalid SVG path data near {data[position:position + 20]!r}")
        tokens.append(match.group())
        position = match.end()
    return tokens


def _arc_cubics(start, end, rx, ry, rotation, large_arc, sweep):
    """Return cubic Bezier approximations for one SVG elliptical arc."""
    x1, y1 = start
    x2, y2 = end
    rx, ry = abs(rx), abs(ry)
    if rx == 0 or ry == 0 or start == end:
        return []

    phi = math.radians(rotation % 360.0)
    cos_phi, sin_phi = math.cos(phi), math.sin(phi)
    dx, dy = (x1 - x2) / 2.0, (y1 - y2) / 2.0
    xp = cos_phi * dx + sin_phi * dy
    yp = -sin_phi * dx + cos_phi * dy
    scale = xp * xp / (rx * rx) + yp * yp / (ry * ry)
    if scale > 1:
        factor = math.sqrt(scale)
        rx *= factor
        ry *= factor

    numerator = max(0.0, rx * rx * ry * ry - rx * rx * yp * yp - ry * ry * xp * xp)
    denominator = rx * rx * yp * yp + ry * ry * xp * xp
    coefficient = 0.0 if denominator == 0 else math.sqrt(numerator / denominator)
    if bool(large_arc) == bool(sweep):
        coefficient = -coefficient
    cxp = coefficient * rx * yp / ry
    cyp = -coefficient * ry * xp / rx
    cx = cos_phi * cxp - sin_phi * cyp + (x1 + x2) / 2.0
    cy = sin_phi * cxp + cos_phi * cyp + (y1 + y2) / 2.0

    def angle(u, v):
        dot = u[0] * v[0] + u[1] * v[1]
        det = u[0] * v[1] - u[1] * v[0]
        return math.atan2(det, dot)

    u = ((xp - cxp) / rx, (yp - cyp) / ry)
    v = ((-xp - cxp) / rx, (-yp - cyp) / ry)
    theta1 = angle((1.0, 0.0), u)
    delta = angle(u, v)
    if not sweep and delta > 0:
        delta -= 2 * math.pi
    elif sweep and delta < 0:
        delta += 2 * math.pi

    count = max(1, math.ceil(abs(delta) / (math.pi / 2.0)))
    step = delta / count

    def map_unit(point):
        ux, uy = point
        return (
            cx + rx * cos_phi * ux - ry * sin_phi * uy,
            cy + rx * sin_phi * ux + ry * cos_phi * uy,
        )

    result = []
    for index in range(count):
        a0 = theta1 + index * step
        a1 = a0 + step
        alpha = 4.0 / 3.0 * math.tan((a1 - a0) / 4.0)
        p0 = (math.cos(a0), math.sin(a0))
        p3 = (math.cos(a1), math.sin(a1))
        c1 = (p0[0] - alpha * p0[1], p0[1] + alpha * p0[0])
        c2 = (p3[0] + alpha * p3[1], p3[1] - alpha * p3[0])
        result.append((map_unit(c1), map_unit(c2), map_unit(p3)))
    # Avoid accumulating small trigonometric errors at the segment endpoints.
    if result:
        first = result[0]
        last = result[-1]
        result[-1] = (last[0], last[1], end)
        # First segment starts at start implicitly through the current point.
    return result


def _parse_path(data: str) -> list[_Subpath]:
    tokens = _tokens_path(data)
    subpaths: list[_Subpath] = []
    current_subpath: _Subpath | None = None
    current = (0.0, 0.0)
    start = (0.0, 0.0)
    command = None
    previous_command = None
    cubic_control = None
    quadratic_control = None
    index = 0

    def is_command(token):
        return len(token) == 1 and token.isalpha()

    def read(count):
        nonlocal index
        if index + count > len(tokens) or any(is_command(t) for t in tokens[index:index + count]):
            raise SVGParseError(f"not enough coordinates for SVG path command {command}")
        values = [float(token) for token in tokens[index:index + count]]
        index += count
        if not all(math.isfinite(value) for value in values):
            raise SVGParseError("SVG path contains a non-finite coordinate")
        return values

    while index < len(tokens):
        if is_command(tokens[index]):
            command = tokens[index]
            index += 1
            if command in "Zz":
                if current_subpath is not None:
                    current_subpath.close()
                    current = start
                previous_command = command
                cubic_control = quadratic_control = None
                command = None
                continue
        elif command is None:
            raise SVGParseError("SVG path data must begin with a command")

        relative = command.islower()
        upper = command.upper()
        if upper == "M":
            x, y = read(2)
            point = (x + current[0], y + current[1]) if relative else (x, y)
            current = start = point
            current_subpath = _Subpath()
            current_subpath.move_to(point)
            subpaths.append(current_subpath)
            command = "l" if relative else "L"
            previous_command = "M"
            cubic_control = quadratic_control = None
            continue

        if current_subpath is None:
            raise SVGParseError(f"SVG path command {command} appears before moveto")

        if upper == "L":
            x, y = read(2)
            point = (x + current[0], y + current[1]) if relative else (x, y)
            current_subpath.line_to(point)
            current = point
            cubic_control = quadratic_control = None
        elif upper == "H":
            (x,) = read(1)
            point = (current[0] + x if relative else x, current[1])
            current_subpath.line_to(point)
            current = point
            cubic_control = quadratic_control = None
        elif upper == "V":
            (y,) = read(1)
            point = (current[0], current[1] + y if relative else y)
            current_subpath.line_to(point)
            current = point
            cubic_control = quadratic_control = None
        elif upper in ("C", "S"):
            if upper == "C":
                x1, y1, x2, y2, x, y = read(6)
                c1 = (x1 + current[0], y1 + current[1]) if relative else (x1, y1)
                c2 = (x2 + current[0], y2 + current[1]) if relative else (x2, y2)
            else:
                c1 = (
                    (2 * current[0] - cubic_control[0], 2 * current[1] - cubic_control[1])
                    if previous_command in ("C", "S") and cubic_control is not None
                    else current
                )
                x2, y2, x, y = read(4)
                c2 = (x2 + current[0], y2 + current[1]) if relative else (x2, y2)
            point = (x + current[0], y + current[1]) if relative else (x, y)
            current_subpath.cubic_to(c1, c2, point)
            current = point
            cubic_control = c2
            quadratic_control = None
        elif upper in ("Q", "T"):
            if upper == "Q":
                qx, qy, x, y = read(4)
                q = (qx + current[0], qy + current[1]) if relative else (qx, qy)
            else:
                q = (
                    (2 * current[0] - quadratic_control[0], 2 * current[1] - quadratic_control[1])
                    if previous_command in ("Q", "T") and quadratic_control is not None
                    else current
                )
                x, y = read(2)
            point = (x + current[0], y + current[1]) if relative else (x, y)
            c1 = (current[0] + (2.0 / 3.0) * (q[0] - current[0]), current[1] + (2.0 / 3.0) * (q[1] - current[1]))
            c2 = (point[0] + (2.0 / 3.0) * (q[0] - point[0]), point[1] + (2.0 / 3.0) * (q[1] - point[1]))
            current_subpath.cubic_to(c1, c2, point)
            current = point
            quadratic_control = q
            cubic_control = None
        elif upper == "A":
            rx, ry, angle, large, sweep, x, y = read(7)
            if large not in (0.0, 1.0) or sweep not in (0.0, 1.0):
                raise SVGParseError("SVG arc flags must be 0 or 1")
            point = (x + current[0], y + current[1]) if relative else (x, y)
            segments = _arc_cubics(current, point, rx, ry, angle, large, sweep)
            for c1, c2, end in segments:
                current_subpath.cubic_to(c1, c2, end)
            if point != current and not segments:
                current_subpath.line_to(point)
            current = point
            cubic_control = quadratic_control = None
        else:
            raise SVGParseError(f"unsupported SVG path command {command!r}")

        previous_command = upper
        if index < len(tokens) and not is_command(tokens[index]):
            # Repeated coordinate groups reuse the current command.
            continue
        command = None

    return [path for path in subpaths if path.points]


def _poly_points(text: str) -> list[tuple[float, float]]:
    values = _numbers(text)
    if len(values) % 2:
        raise SVGParseError("SVG points must contain x/y coordinate pairs")
    return list(zip(values[::2], values[1::2]))


def _rectangle(x, y, width, height, rx=0.0, ry=0.0) -> _Subpath:
    path = _Subpath()
    if rx <= 0 and ry <= 0:
        path.move_to((x, y))
        path.line_to((x + width, y))
        path.line_to((x + width, y + height))
        path.line_to((x, y + height))
        path.close()
        return path
    rx = min(abs(rx or ry), abs(width) / 2.0)
    ry = min(abs(ry or rx), abs(height) / 2.0)
    path.move_to((x + rx, y))
    path.cubic_to((x + rx * (1 - _KAPPA), y), (x, y + ry * (1 - _KAPPA)), (x, y + ry))
    path.line_to((x, y + height - ry))
    path.cubic_to((x, y + height - ry * (1 - _KAPPA)), (x + rx * (1 - _KAPPA), y + height), (x + rx, y + height))
    path.line_to((x + width - rx, y + height))
    path.cubic_to((x + width - rx * (1 - _KAPPA), y + height), (x + width, y + height - ry * (1 - _KAPPA)), (x + width, y + height - ry))
    path.line_to((x + width, y + ry))
    path.cubic_to((x + width, y + ry * (1 - _KAPPA)), (x + width - rx * (1 - _KAPPA), y), (x + width - rx, y))
    path.close()
    return path


def _ellipse(cx, cy, rx, ry) -> _Subpath:
    path = _Subpath()
    path.move_to((cx + rx, cy))
    path.cubic_to((cx + rx, cy + _KAPPA * ry), (cx + _KAPPA * rx, cy + ry), (cx, cy + ry))
    path.cubic_to((cx - _KAPPA * rx, cy + ry), (cx - rx, cy + _KAPPA * ry), (cx - rx, cy))
    path.cubic_to((cx - rx, cy - _KAPPA * ry), (cx - _KAPPA * rx, cy - ry), (cx, cy - ry))
    path.cubic_to((cx + _KAPPA * rx, cy - ry), (cx + rx, cy - _KAPPA * ry), (cx + rx, cy))
    path.close()
    return path


def _add_shape(canvas: Canvas, paths, matrix, style, opacity, desc, viewport):
    fill_value = style.get("fill", "black")
    stroke_value = style.get("stroke", "none")
    fill_alpha = opacity * _opacity(style.get("fill-opacity"))
    stroke_alpha = opacity * _opacity(style.get("stroke-opacity"))
    current_color = style.get("color", "black")
    fill = _color(fill_value, fill_alpha, current_color)
    stroke = _color(stroke_value, stroke_alpha, current_color)
    if style.get("fill-rule", "nonzero").lower() not in ("nonzero", "non-zero") and fill is not None:
        raise UnsupportedSVGElementError("SVG evenodd fill rules are not supported yet")
    if style.get("stroke-dasharray", "none").lower() not in ("none", "0", "0px") and stroke is not None:
        raise UnsupportedSVGElementError("SVG dashed strokes are not supported yet")
    stroke_width = _length(style.get("stroke-width", "1"), axis="width", viewport=viewport)
    if stroke_width < 0:
        raise SVGParseError("SVG stroke-width must not be negative")
    a, b, c, d, _, _ = matrix
    stroke_width *= math.sqrt(abs(a * d - b * c))
    linecap = style.get("stroke-linecap", "butt").lower()
    linejoin = style.get("stroke-linejoin", "miter").lower()
    if stroke is not None and linecap not in ("butt", "round"):
        raise UnsupportedSVGElementError(f"SVG stroke-linecap={linecap!r} is not supported yet")
    if stroke is not None and linejoin not in ("miter", "round"):
        raise UnsupportedSVGElementError(f"SVG stroke-linejoin={linejoin!r} is not supported yet")

    for index, path in enumerate(paths):
        label = desc if len(paths) == 1 else f"{desc} ({index + 1})"
        if fill is not None and len(path.points) >= 2:
            layer = canvas.add_region_layer(label)
            layer.color = fill
            # SVG fills implicitly close open subpaths.
            layer.bline = path.to_spline(matrix, loop=True)
        if stroke is not None and stroke_width > 0 and len(path.points) >= 2:
            layer = canvas.add_outline_layer(label)
            layer.color = stroke
            layer.width = stroke_width
            if not path.closed:
                rounded = linecap == "round"
                layer.round_tip_begin = rounded
                layer.round_tip_end = rounded
            layer.sharp_cusps = linejoin == "miter"
            layer.bline = path.to_spline(matrix)


def _viewport(root: ET.Element):
    raw_viewbox = root.get("viewBox") or root.get("viewbox")
    if raw_viewbox:
        values = _numbers(raw_viewbox)
        if len(values) != 4 or values[2] <= 0 or values[3] <= 0:
            raise SVGParseError("SVG viewBox must contain min-x min-y positive-width positive-height")
        min_x, min_y, vb_width, vb_height = values
        viewport = (min_x, min_y, vb_width, vb_height)
        width = _length(root.get("width"), axis="width", viewport=viewport, default=vb_width)
        height = _length(root.get("height"), axis="height", viewport=viewport, default=vb_height)
    else:
        width = _length(root.get("width"), axis="width", viewport=(0, 0, 300, 150), default=300)
        height = _length(root.get("height"), axis="height", viewport=(0, 0, width, 150), default=150)
        min_x = min_y = 0.0
        vb_width, vb_height = width, height
        viewport = (min_x, min_y, vb_width, vb_height)
    if width <= 0 or height <= 0:
        raise SVGParseError("SVG width and height must be positive")
    return max(1, round(width)), max(1, round(height)), viewport


def parse_svg(source: Any, *, fps: float = 24.0) -> Canvas:
    """Parse SVG text, bytes, a path, stream, or Element into a Synpyg Canvas.

    Coordinates are preserved in SVG user units. The canvas view box is
    converted to Synfig's y-up coordinate convention. The importer currently
    supports common geometric shapes and solid fill/stroke styling; see the
    module docstring for the supported subset.
    """
    root = _parse_xml(source)
    width, height, viewport = _viewport(root)
    min_x, min_y, vb_width, vb_height = viewport
    canvas = Canvas(
        width=width,
        height=height,
        fps=fps,
        view_box=(min_x, -min_y, min_x + vb_width, -(min_y + vb_height)),
        name=root.get("id"),
    )

    initial_style = {
        "fill": "black", "fill-opacity": "1", "fill-rule": "nonzero",
        "stroke": "none", "stroke-width": "1", "stroke-opacity": "1",
        "color": "black", "display": "inline", "visibility": "visible",
    }

    def walk(element, parent_matrix, parent_style, parent_opacity):
        tag = _local_name(element.tag)
        if element.get("class"):
            raise UnsupportedSVGElementError(
                "CSS class selectors are not supported; use presentation attributes or inline styles"
            )
        style = _style(element, parent_style)
        for unsupported in ("clip-path", "mask", "filter", "marker-start", "marker-mid", "marker-end", "vector-effect"):
            value = element.get(unsupported) or style.get(unsupported)
            if value and value.strip().lower() not in ("none", "none !important"):
                raise UnsupportedSVGElementError(f"SVG {unsupported} is not supported yet")
        if style.get("display", "inline").lower() == "none":
            return
        visible = style.get("visibility", "visible").lower() not in ("hidden", "collapse")
        opacity_text = element.get("opacity")
        for declaration in element.get("style", "").split(";"):
            if ":" in declaration and declaration.split(":", 1)[0].strip().lower() == "opacity":
                opacity_text = declaration.split(":", 1)[1].strip().removesuffix("!important").strip()
        own_opacity = _opacity(opacity_text, 1.0)
        opacity = parent_opacity * own_opacity
        matrix = _matrix_multiply(parent_matrix, _transform(element.get("transform")))
        desc = element.get("id") or element.get("aria-label") or tag

        if tag in ("svg", "g", "a", "switch"):
            if tag == "svg" and element is not root:
                raise UnsupportedSVGElementError("nested <svg> viewports are not supported")
            for child in element:
                walk(child, matrix, style, opacity)
            return
        if not visible:
            return
        if tag == "style":
            if (element.text or "").strip():
                raise UnsupportedSVGElementError("embedded CSS stylesheets are not supported yet")
            return
        if tag in ("defs", "metadata", "title", "desc", "symbol", "clipPath", "mask", "filter"):
            return

        if tag == "path":
            paths = _parse_path(element.get("d", ""))
        elif tag == "rect":
            x = _length(element.get("x", "0"), axis="x", viewport=viewport)
            y = _length(element.get("y", "0"), axis="y", viewport=viewport)
            w = _length(element.get("width"), axis="width", viewport=viewport)
            h = _length(element.get("height"), axis="height", viewport=viewport)
            if w < 0 or h < 0:
                raise SVGParseError("SVG rectangle width and height must not be negative")
            if w == 0 or h == 0:
                return
            rx = _length(element.get("rx", "0"), axis="width", viewport=viewport)
            ry = _length(element.get("ry", "0"), axis="height", viewport=viewport)
            if rx < 0 or ry < 0:
                raise SVGParseError("SVG rectangle corner radii must not be negative")
            paths = [_rectangle(x, y, w, h, rx, ry)]
        elif tag == "circle":
            cx = _length(element.get("cx", "0"), axis="x", viewport=viewport)
            cy = _length(element.get("cy", "0"), axis="y", viewport=viewport)
            radius = _length(element.get("r"), axis="width", viewport=viewport)
            if radius < 0:
                raise SVGParseError("SVG circle radius must not be negative")
            if radius == 0:
                return
            paths = [_ellipse(cx, cy, radius, radius)]
        elif tag == "ellipse":
            cx = _length(element.get("cx", "0"), axis="x", viewport=viewport)
            cy = _length(element.get("cy", "0"), axis="y", viewport=viewport)
            rx = _length(element.get("rx"), axis="width", viewport=viewport)
            ry = _length(element.get("ry"), axis="height", viewport=viewport)
            if rx < 0 or ry < 0:
                raise SVGParseError("SVG ellipse radii must not be negative")
            if rx == 0 or ry == 0:
                return
            paths = [_ellipse(cx, cy, rx, ry)]
        elif tag in ("polyline", "polygon"):
            coordinates = _poly_points(element.get("points", ""))
            if len(coordinates) < 2:
                return
            path = _Subpath()
            path.move_to(coordinates[0])
            for point in coordinates[1:]:
                path.line_to(point)
            if tag == "polygon":
                path.close()
            paths = [path]
        elif tag == "line":
            x1 = _length(element.get("x1", "0"), axis="x", viewport=viewport)
            y1 = _length(element.get("y1", "0"), axis="y", viewport=viewport)
            x2 = _length(element.get("x2", "0"), axis="x", viewport=viewport)
            y2 = _length(element.get("y2", "0"), axis="y", viewport=viewport)
            path = _Subpath()
            path.move_to((x1, y1))
            path.line_to((x2, y2))
            paths = [path]
            style = dict(style, fill="none")
        else:
            raise UnsupportedSVGElementError(f"unsupported SVG element <{tag}>")

        if "url(" in style.get("fill", "").lower() or "url(" in style.get("stroke", "").lower():
            raise UnsupportedSVGElementError("SVG gradient/pattern paints are not supported yet")
        _add_shape(canvas, paths, matrix, style, opacity, desc, viewport)

    try:
        walk(root, _IDENTITY, initial_style, 1.0)
    except SVGParseError:
        raise
    except (TypeError, ValueError, OverflowError) as exc:
        raise SVGParseError(f"could not convert SVG content: {exc}") from exc
    return canvas


def load_svg(path: Any, *, fps: float = 24.0) -> Canvas:
    """Load an SVG file from a filesystem path into a Synpyg Canvas."""
    if not isinstance(path, (str, os.PathLike)):
        raise TypeError("load_svg expects a filesystem path")
    return parse_svg(path, fps=fps)


__all__ = ["SVGParseError", "UnsupportedSVGElementError", "load_svg", "parse_svg"]
