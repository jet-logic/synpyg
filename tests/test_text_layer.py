import unittest
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.layer import TextLayer
from synpyg.xmlio import SIFParseError, parse_sif, registered_layers
from synpyg.value import Color, Real, String, Vector


class TextLayerTest(unittest.TestCase):
    def test_layer_is_registered_with_current_version(self):
        self.assertIs(registered_layers()["text"], TextLayer)
        layer = TextLayer()
        self.assertEqual(layer.layer_type, "text")
        self.assertEqual(layer.version, "0.5")

    def test_constructor_sets_optional_text_without_changing_description(self):
        layer = TextLayer("Title", text="Hello")
        self.assertEqual(layer.desc, "Title")
        self.assertIsInstance(layer.text.value, String)
        self.assertEqual(layer.text.value.data, "Hello")

    def test_text_layer_serializes_all_supported_parameters(self):
        layer = TextLayer("Caption", text="Hello, world")
        layer.color = (0.1, 0.2, 0.3, 1.0)
        layer.family = "Noto Sans"
        layer.style = TextLayer.STYLE_ITALIC
        layer.weight = TextLayer.WEIGHT_BOLD
        layer.direction = TextLayer.DIRECTION_RTL
        layer.compress = 0.9
        layer.vcompress = 1.1
        layer.size = (0.25, 0.5)
        layer.orient = (0.5, 0.5)
        layer.origin = (1.0, 2.0)
        layer.use_kerning = True
        layer.grid_fit = False
        layer.invert = False
        layer.font = "custom-font.ttf"
        layer.blend_method = 1
        layer.amount = 0.75
        layer.z_depth = 3.0

        element = layer.to_xml_element(ET)
        self.assertEqual(element.get("type"), "text")
        self.assertEqual(element.get("version"), "0.5")
        self.assertEqual(element.get("desc"), "Caption")
        params = {p.get("name"): p[0] for p in element.findall("param")}
        self.assertEqual(
            set(params),
            {
                "z_depth", "amount", "blend_method", "text", "color", "family",
                "style", "weight", "direction", "compress", "vcompress", "size",
                "orient", "origin", "use_kerning", "grid_fit", "invert", "font",
            },
        )
        self.assertEqual(params["text"].get("value"), "Hello, world")
        self.assertEqual(params["family"].get("value"), "Noto Sans")
        self.assertEqual(params["style"].get("value"), "2")
        self.assertEqual(params["weight"].get("value"), "700")
        self.assertEqual(params["direction"].get("value"), "2")
        self.assertEqual(params["origin"].findtext("x"), "1")
        self.assertEqual(params["origin"].findtext("y"), "2")

    def test_add_text_layer_appends_and_inserts_before(self):
        canvas = Canvas()
        first = canvas.add_circle_layer("Circle")
        text = canvas.add_text_layer("Caption", text="Welcome")
        later = canvas.add_circle_layer("Later")
        inserted = canvas.add_text_layer("Inserted", before=later, text="Before")

        self.assertEqual(list(canvas), [first, text, inserted, later])
        self.assertIsInstance(inserted, TextLayer)
        self.assertEqual(inserted.text.value.data, "Before")

    def test_parser_reads_text_layer_and_legacy_pos_alias(self):
        source = """<canvas version="1.2" width="100" height="100" fps="24">
          <layer type="text" active="true" version="0.2">
            <param name="text"><string>Two\nlines</string></param>
            <param name="family"><string>Sans Serif</string></param>
            <param name="style"><integer value="0"/></param>
            <param name="weight"><integer value="400"/></param>
            <param name="direction"><integer value="1"/></param>
            <param name="pos"><vector><x>3</x><y>-2</y></vector></param>
            <param name="use_kerning"><bool value="true"/></param>
            <param name="grid_fit"><bool value="false"/></param>
          </layer>
        </canvas>"""
        canvas = parse_sif(source)
        layer = canvas.first_child()

        self.assertIsInstance(layer, TextLayer)
        self.assertEqual(layer.version, "0.2")
        self.assertEqual(layer.text.value.data, "Two\nlines")
        self.assertEqual(layer.family.value.data, "Sans Serif")
        self.assertEqual(layer.direction.value.data, 1)
        self.assertEqual(layer.origin.value.data, (3.0, -2.0))
        self.assertTrue(layer.use_kerning.value.data)
        self.assertFalse(layer.grid_fit.value.data)

        saved = layer.to_xml_element(ET)
        self.assertIsNotNone(saved.find("param[@name='origin']/vector"))
        self.assertIsNone(saved.find("param[@name='pos']"))

    def test_parses_synfig_text_layer_parameter_vocabulary(self):
        source = """<canvas version="1.2" width="480" height="270" fps="24">
          <layer type="text" active="true" version="0.2">
            <param name="z_depth"><real value="0"/></param>
            <param name="amount"><real value="1"/></param>
            <param name="blend_method"><integer value="1"/></param>
            <param name="text"><string>Text Layer</string></param>
            <param name="color"><color><r>0</r><g>0</g><b>0</b><a>1</a></color></param>
            <param name="family"><string>Sans Serif</string></param>
            <param name="style"><integer value="0"/></param>
            <param name="weight"><integer value="400"/></param>
            <param name="compress"><real value="1"/></param>
            <param name="vcompress"><real value="1"/></param>
            <param name="size"><vector><x>0.25</x><y>0.25</y></vector></param>
            <param name="orient"><vector><x>0.5</x><y>0.5</y></vector></param>
            <param name="pos"><vector><x>0</x><y>0</y></vector></param>
            <param name="use_kerning"><bool value="true"/></param>
            <param name="grid_fit"><bool value="false"/></param>
          </layer>
        </canvas>"""
        canvas = parse_sif(source)
        layer = canvas.first_child()

        self.assertIsInstance(layer.color.value, Color)
        self.assertEqual(layer.color.value.data, (0.0, 0.0, 0.0, 1.0))
        self.assertIsInstance(layer.compress.value, Real)
        self.assertEqual(layer.compress.value.data, 1.0)
        self.assertEqual(layer.vcompress.value.data, 1.0)
        self.assertIsInstance(layer.size.value, Vector)
        self.assertEqual(layer.size.value.data, (0.25, 0.25))
        self.assertEqual(layer.orient.value.data, (0.5, 0.5))
        self.assertEqual(layer.origin.value.data, (0.0, 0.0))

        round_trip = parse_sif(
            ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        )
        round_trip_layer = round_trip.first_child()
        self.assertEqual(round_trip_layer.text.value.data, "Text Layer")
        self.assertEqual(round_trip_layer.origin.value.data, (0.0, 0.0))

    def test_parser_preserves_whitespace_in_multiline_text(self):
        content = "  leading spaces\nsecond line\ntrailing spaces  "
        text = ET.Element("canvas", {"version": "1.2", "width": "10", "height": "10", "fps": "24"})
        layer = ET.SubElement(text, "layer", {"type": "text", "active": "true", "version": "0.5"})
        param = ET.SubElement(layer, "param", {"name": "text"})
        value = ET.SubElement(param, "string")
        value.text = content

        parsed = parse_sif(ET.tostring(text, encoding="unicode"))
        self.assertEqual(parsed.first_child().text.value.data, content)

    def test_legacy_pos_and_current_origin_duplicate_is_rejected(self):
        source = """<canvas version="1.2" width="10" height="10" fps="24">
          <layer type="text" active="true" version="0.5">
            <param name="pos"><vector><x>0</x><y>0</y></vector></param>
            <param name="origin"><vector><x>1</x><y>1</y></vector></param>
          </layer>
        </canvas>"""
        with self.assertRaisesRegex(SIFParseError, "duplicate parameter 'origin'"):
            parse_sif(source)

    def test_font_parameter_is_parsed_as_a_known_text_parameter(self):
        source = """<canvas version="1.2" width="10" height="10" fps="24">
          <layer type="text" active="true" version="0.5">
            <param name="font"><string>fonts/example.ttf</string></param>
          </layer>
        </canvas>"""
        layer = parse_sif(source).first_child()
        self.assertEqual(layer.font.value.data, "fonts/example.ttf")
        self.assertEqual(len([p for p in layer.to_xml_element(ET) if p.get("name") == "font"]), 1)

    def test_text_layer_can_be_nested_in_a_group(self):
        canvas = Canvas()
        group = canvas.add_group_layer("Titles")
        text = group.add_text_layer("Main title", text="Chapter 1")
        self.assertIs(group.first_child(), text)
        serialized = canvas.to_xml_element(ET)
        text_value = serialized.find(".//param[@name='text']/string")
        self.assertIsNotNone(text_value)
        self.assertEqual(text_value.get("value"), "Chapter 1")


if __name__ == "__main__":
    unittest.main()
