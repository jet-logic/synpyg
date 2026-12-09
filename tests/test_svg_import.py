import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.layer import OutlineLayer, RegionLayer
from synpyg import parse_svg as parse_svg_from_package
from synpyg.svg import SVGParseError, UnsupportedSVGElementError, load_svg, parse_svg


class SVGImportTests(unittest.TestCase):
    def test_parse_svg_string_creates_canvas_and_region(self):
        svg = '''<svg xmlns="http://www.w3.org/2000/svg" width="120" height="80"
                     viewBox="10 20 120 80">
          <rect id="background" x="10" y="20" width="120" height="80" fill="#336699"/>
        </svg>'''
        canvas = parse_svg(svg)
        self.assertIsInstance(canvas, Canvas)
        self.assertEqual((canvas.width, canvas.height), (120, 80))
        self.assertEqual(canvas.view_box, (10.0, -20.0, 130.0, -100.0))
        self.assertEqual(len(list(canvas)), 1)
        layer = list(canvas)[0]
        self.assertIsInstance(layer, RegionLayer)
        self.assertEqual(layer.desc, "background")
        self.assertEqual(layer.color.value.data, (0x33 / 255, 0x66 / 255, 0x99 / 255, 1.0))
        self.assertTrue(layer.bline.value.loop)

    def test_parse_svg_file_path_and_file_object(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "shape.svg"
            path.write_text('<svg width="30" height="20"><circle cx="10" cy="8" r="4"/></svg>')
            from_path = load_svg(path)
            self.assertEqual((from_path.width, from_path.height), (30, 20))
            self.assertEqual(len(list(from_path)), 1)
            with path.open("rb") as stream:
                from_stream = parse_svg(stream)
            self.assertEqual(len(list(from_stream)), 1)

    def test_parse_svg_bytes_and_element(self):
        payload = b'<svg width="10" height="10"><polygon points="0,0 8,0 4,8"/></svg>'
        from_bytes = parse_svg(payload)
        root = ET.fromstring(payload)
        from_element = parse_svg(root)
        self.assertEqual(len(list(from_bytes)), 1)
        self.assertEqual(len(list(from_element)), 1)

    def test_inherited_styles_transforms_and_opacity(self):
        svg = '''<svg width="100" height="100">
          <g fill="red" opacity="0.5" transform="translate(10 20)">
            <rect x="1" y="2" width="10" height="8" fill-opacity="0.5"/>
          </g>
        </svg>'''
        canvas = parse_svg(svg)
        layer = list(canvas)[0]
        self.assertEqual(layer.color.value.data[0:3], (1.0, 0.0, 0.0))
        self.assertAlmostEqual(layer.color.value.data[3], 0.25)
        first = layer.bline.value.points[0]
        self.assertEqual(first.vertex.data, (11.0, -22.0))

    def test_path_cubic_and_quadratic_commands_preserve_tangents(self):
        svg = '<svg width="100" height="100"><path d="M 0 0 C 10 0 10 10 20 10 Q 25 15 30 10" fill="none" stroke="blue"/></svg>'
        canvas = parse_svg(svg)
        layer = list(canvas)[0]
        self.assertIsInstance(layer, OutlineLayer)
        self.assertEqual(len(layer.bline.value.points), 3)
        first, middle, last = layer.bline.value.points
        # Synfig stores incoming as t1 and reversed outgoing as t2.
        self.assertEqual(first.tangent1.data, (0.0, 0.0))
        self.assertEqual(first.tangent2.data, (-10.0, 0.0))
        self.assertEqual(middle.tangent1.data, (-10.0, 0.0))
        self.assertAlmostEqual(middle.tangent2.data[0], -10.0 / 3.0)
        self.assertAlmostEqual(middle.tangent2.data[1], 10.0 / 3.0)
        self.assertEqual(last.vertex.data, (30.0, -10.0))
        self.assertFalse(layer.bline.value.loop)

    def test_smooth_cubic_arc_and_relative_path_commands(self):
        svg = '<svg width="100" height="100"><path d="m10 10 c5 0 5 5 10 5 s5 -5 10 -5 a5 5 0 0 1 10 0" fill="none" stroke="black"/></svg>'
        canvas = parse_svg(svg)
        layer = list(canvas)[0]
        self.assertIsInstance(layer, OutlineLayer)
        self.assertGreaterEqual(len(layer.bline.value.points), 4)
        self.assertEqual(layer.bline.value.points[0].vertex.data, (10.0, -10.0))

    def test_stroke_only_polyline_becomes_open_outline(self):
        canvas = parse_svg('<svg><polyline points="0,0 10,0 10,10" fill="none" stroke="#ff000080" stroke-width="4"/></svg>')
        layers = list(canvas)
        self.assertEqual(len(layers), 1)
        layer = layers[0]
        self.assertIsInstance(layer, OutlineLayer)
        self.assertFalse(layer.bline.value.loop)
        self.assertEqual(layer.width.value.data, 4.0)
        self.assertIs(layer.round_tip_begin.value.data, False)
        self.assertIs(layer.round_tip_end.value.data, False)
        self.assertAlmostEqual(layer.color.value.data[3], 128 / 255)

    def test_multiple_subpaths_are_imported_as_separate_layers(self):
        canvas = parse_svg('<svg><path d="M0 0L5 0L5 5Z M10 10L15 10L15 15Z"/></svg>')
        self.assertEqual(len(list(canvas)), 2)
        self.assertTrue(all(layer.bline.value.loop for layer in canvas))

    def test_rounded_rectangle_and_ellipse_are_imported(self):
        canvas = parse_svg('<svg><rect x="1" y="2" width="10" height="8" rx="2"/><ellipse cx="30" cy="20" rx="5" ry="3"/></svg>')
        layers = list(canvas)
        self.assertEqual(len(layers), 2)
        self.assertGreater(len(layers[0].bline.value.points), 4)
        self.assertEqual(len(layers[1].bline.value.points), 4)

    def test_fill_none_and_display_none_are_respected(self):
        canvas = parse_svg('<svg><rect width="10" height="10" fill="none"/><circle r="2" style="display:none"/></svg>')
        self.assertEqual(list(canvas), [])

    def test_malformed_svg_and_non_svg_root_raise_domain_error(self):
        for source in ("<svg>", "<html/>", '<svg><rect width="x" height="2"/></svg>'):
            with self.subTest(source=source), self.assertRaises(SVGParseError):
                parse_svg(source)

    def test_unknown_drawable_element_and_gradient_paint_are_explicit(self):
        with self.assertRaises(UnsupportedSVGElementError):
            parse_svg('<svg><text x="0" y="10">hello</text></svg>')
        with self.assertRaises(UnsupportedSVGElementError):
            parse_svg('<svg><rect width="10" height="10" fill="url(#grad)"/></svg>')

    def test_invalid_dtd_is_rejected(self):
        source = '<!DOCTYPE svg [<!ENTITY x "boom">]><svg>&x;</svg>'
        with self.assertRaisesRegex(SVGParseError, "DOCTYPE"):
            parse_svg(source)

    def test_fps_is_forwarded_and_package_exports_parser(self):
        canvas = parse_svg('<svg/>', fps=30)
        self.assertEqual(canvas.fps, 30.0)
        self.assertIsInstance(parse_svg_from_package('<svg/>'), Canvas)

    def test_svg_percentages_are_relative_to_viewbox(self):
        canvas = parse_svg('<svg viewBox="10 20 200 100"><rect x="10%" y="20%" width="50%" height="25%"/></svg>')
        point = list(canvas)[0].bline.value.points[0]
        self.assertEqual(point.vertex.data, (30.0, -40.0))

    def test_round_line_ends_and_joins_map_to_outline_parameters(self):
        canvas = parse_svg('<svg><path d="M0 0L5 5L10 0" fill="none" stroke="black" stroke-linecap="round" stroke-linejoin="round"/></svg>')
        layer = list(canvas)[0]
        self.assertIs(layer.round_tip_begin.value.data, True)
        self.assertIs(layer.round_tip_end.value.data, True)
        self.assertIs(layer.sharp_cusps.value.data, False)

    def test_unsupported_svg_features_fail_instead_of_being_dropped(self):
        sources = (
            '<svg><g clip-path="url(#clip)"><rect width="10" height="10"/></g></svg>',
            '<svg><style>.shape { fill: red; }</style><rect class="shape" width="10" height="10"/></svg>',
            '<svg><path d="M0 0L5 5" stroke="black" stroke-linecap="square" fill="none"/></svg>',
        )
        for source in sources:
            with self.subTest(source=source), self.assertRaises(UnsupportedSVGElementError):
                parse_svg(source)

    def test_imported_canvas_serializes_to_synfig_xml(self):
        canvas = parse_svg('<svg><path d="M0 0 C2 0 2 4 4 4 Z" fill="red"/></svg>')
        xml = canvas.to_xml_element(ET)
        self.assertEqual(xml.tag, "canvas")
        self.assertEqual(xml.find("layer").get("type"), "region")
        self.assertIsNotNone(xml.find("layer/param[@name='bline']/bline/entry/composite"))


if __name__ == "__main__":
    unittest.main()
