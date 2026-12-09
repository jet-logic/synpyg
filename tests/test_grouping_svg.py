import io
import unittest
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.layer import GroupLayer, RegionLayer
from synpyg.svg import SVGParseError


SVG = '''<svg xmlns="http://www.w3.org/2000/svg" width="80" height="40" viewBox="0 0 80 40">
  <rect id="background" x="2" y="3" width="20" height="10" fill="#ff0000"/>
</svg>'''


class GroupingAddSVGTests(unittest.TestCase):
    def test_add_svg_imports_into_a_new_group_layer(self):
        root = Canvas()

        imported = root.add_svg(SVG, "Imported SVG", fps=30)

        self.assertIsInstance(imported, GroupLayer)
        self.assertEqual(list(root), [imported])
        self.assertEqual(imported.desc, "Imported SVG")
        self.assertEqual(imported.canvas.value.fps, 30)
        self.assertEqual(imported.canvas.value.width, 80)
        self.assertEqual(imported.canvas.value.height, 40)
        self.assertEqual(len(list(imported)), 1)
        self.assertIsInstance(list(imported)[0], RegionLayer)
        self.assertEqual(list(imported)[0].desc, "background")

        xml = root.to_xml_element(ET)
        embedded_canvas = xml.find("layer/param[@name='canvas']/canvas")
        self.assertIsNotNone(embedded_canvas)
        self.assertEqual(embedded_canvas.find("layer").get("type"), "region")

    def test_add_svg_accepts_file_like_objects(self):
        root = Canvas()
        imported = root.add_svg(io.StringIO(SVG))
        self.assertIsInstance(imported, GroupLayer)
        self.assertEqual(len(list(imported)), 1)

    def test_add_svg_inserts_before_existing_layer(self):
        root = Canvas()
        existing = root.add_circle_layer("Existing")

        imported = root.add_svg(SVG, before=existing)

        self.assertEqual(list(root), [imported, existing])

    def test_add_svg_works_on_nested_groupings(self):
        root = Canvas()
        parent = root.add_group_layer("Parent")

        imported = parent.add_svg(SVG)

        self.assertIsInstance(imported, GroupLayer)
        self.assertEqual(list(root), [parent])
        self.assertEqual(list(parent), [imported])
        self.assertEqual(len(list(imported)), 1)

    def test_invalid_svg_does_not_insert_a_group(self):
        root = Canvas()
        existing = root.add_circle_layer("Existing")

        with self.assertRaises(SVGParseError):
            root.add_svg("<not-svg/>")

        self.assertEqual(list(root), [existing])

    def test_canvas_cannot_be_overridden(self):
        with self.assertRaisesRegex(TypeError, "do not pass canvas"):
            Canvas().add_svg(SVG, canvas=Canvas())


if __name__ == "__main__":
    unittest.main()
