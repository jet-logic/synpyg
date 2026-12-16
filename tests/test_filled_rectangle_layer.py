"""Regression coverage for Synfig's native filled_rectangle layer."""

import unittest
from xml.etree import ElementTree as ET

from synpyg.shapes import FilledRectangleLayer
from synpyg.xmlio import parse_sif


class FilledRectangleLayerTests(unittest.TestCase):
    def test_nested_paste_canvas_filled_rectangle_parses_and_round_trips(self):
        source = """<canvas version="0.7" width="128" height="128" fps="24">
          <layer type="PasteCanvas" active="true" version="0.1">
            <param name="canvas"><canvas>
              <layer type="PasteCanvas" active="true" version="0.1">
                <param name="canvas"><canvas>
                  <layer type="filled_rectangle" active="true" version="0.1">
                    <param name="z_depth"><real value="0"/></param>
                    <param name="amount"><real value="1"/></param>
                    <param name="blend_method"><integer value="19"/></param>
                    <param name="color"><color>
                      <r>1</r><g>1</g><b>1</b><a>1</a>
                    </color></param>
                    <param name="point1"><vector><x>-1.341</x><y>-0.295</y></vector></param>
                    <param name="point2"><vector><x>-2.582</x><y>2.525</y></vector></param>
                    <param name="feather_x"><real value="0"/></param>
                    <param name="feather_y"><real value="0"/></param>
                    <param name="bevel"><real value="0"/></param>
                    <param name="bevCircle"><bool value="false"/></param>
                  </layer>
                </canvas></param>
                <param name="zoom"><real value="0.75"/></param>
                <param name="time_offset"><time value="0s"/></param>
              </layer>
            </canvas></param>
            <param name="zoom"><real value="-0.05"/></param>
            <param name="time_offset"><time value="0s"/></param>
          </layer>
        </canvas>"""

        parsed = parse_sif(source)
        outer_group = parsed.first_child()
        middle_group = outer_group.canvas.value.first_child()
        filled_rectangle = middle_group.canvas.value.first_child()

        self.assertIsInstance(filled_rectangle, FilledRectangleLayer)
        self.assertEqual(filled_rectangle.layer_type, "filled_rectangle")
        self.assertEqual(filled_rectangle.point1.value.data, (-1.341, -0.295))
        self.assertEqual(filled_rectangle.point2.value.data, (-2.582, 2.525))
        self.assertIs(filled_rectangle.bev_circle.value.data, False)

        serialized = ET.tostring(parsed.to_xml_element(ET), encoding="unicode")
        self.assertIn('<param name="bevCircle">', serialized)
        self.assertIn('<param name="feather_x">', serialized)
        self.assertIn('<param name="feather_y">', serialized)

        reparsed = parse_sif(serialized)
        reparsed_layer = (
            reparsed.first_child().canvas.value.first_child().canvas.value.first_child()
        )
        self.assertIsInstance(reparsed_layer, FilledRectangleLayer)
        self.assertIs(reparsed_layer.bev_circle.value.data, False)

    def test_friendly_circular_bevel_alias_uses_native_parameter_name(self):
        layer = FilledRectangleLayer()
        layer.keep_bevel_circular = True

        element = layer.to_xml_element(ET)
        param = element.find("param[@name='bevCircle']/bool")

        self.assertIsNotNone(param)
        self.assertEqual(param.get("value"), "true")


if __name__ == "__main__":
    unittest.main()
