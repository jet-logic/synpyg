"""Compatibility regressions found while loading representative Synfig files."""

import unittest
from xml.etree import ElementTree as ET

from synpyg import parse_sif
from synpyg.blurs import MotionBlurLayer
from synpyg.valuenode import Linear


class SIFSampleCompatibilityTests(unittest.TestCase):
    def test_linear_value_node_is_parsed_and_round_trips(self):
        source = """<canvas version="1.2">
          <defs>
            <linear type="angle" id="angle-rate">
              <slope><angle value="2500" /></slope>
              <offset><angle value="15" /></offset>
            </linear>
          </defs>
        </canvas>"""

        canvas = parse_sif(source)
        node = canvas.defs["angle-rate"]
        self.assertIsInstance(node, Linear)
        self.assertEqual(node.output_type, "angle")
        self.assertEqual(node.links["slope"].data, 2500.0)
        self.assertEqual(node.links["offset"].data, 15.0)

        saved = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        self.assertIn('<linear id="angle-rate" type="angle">', saved)
        reparsed = parse_sif(saved)
        self.assertIsInstance(reparsed.defs["angle-rate"], Linear)

    def test_group_canvas_nested_defs_are_preserved_before_layers(self):
        source = """<canvas version="1.2" width="10" height="10" fps="30">
          <layer type="group" version="0.1">
            <param name="canvas"><canvas>
              <name>Inner</name>
              <meta name="author">Ada</meta>
              <defs><real value="0.5" id="local-scale" /></defs>
              <layer type="motion_blur" version="0.2">
                <param name="aperture"><time value="12f" /></param>
              </layer>
            </canvas></param>
          </layer>
        </canvas>"""

        canvas = parse_sif(source)
        inner = canvas.first_child().canvas.value
        self.assertEqual(inner.fps, 30.0)
        self.assertEqual(inner.author, "Ada")
        self.assertEqual(inner.first_child().aperture.value.data, 0.4)

        saved = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        nested = ET.fromstring(saved).find("layer/param[@name='canvas']/canvas")
        self.assertIsNotNone(nested.find("defs/real[@id='local-scale']"))
        self.assertEqual(
            [child.tag for child in nested], ["name", "meta", "defs", "layer"]
        )

        reparsed = parse_sif(saved)
        self.assertEqual(
            reparsed.first_child().canvas.value.first_child().aperture.value.data,
            0.4,
        )

    def test_motion_blur_native_layer_spelling_is_recognized(self):
        source = """<canvas version="1.2">
          <layer type="MotionBlur" version="0.1">
            <param name="aperture"><time value="0.5s" /></param>
            <param name="subsamples_factor"><real value="1" /></param>
            <param name="subsampling_type"><integer value="2" /></param>
            <param name="subsample_start"><real value="0" /></param>
            <param name="subsample_end"><real value="1" /></param>
          </layer>
        </canvas>"""

        canvas = parse_sif(source)
        layer = canvas.first_child()
        self.assertIsInstance(layer, MotionBlurLayer)
        self.assertEqual(layer.layer_type, "MotionBlur")
        saved = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        self.assertIn('type="MotionBlur"', saved)

    def test_animated_bline_components_and_entry_attributes_are_preserved(self):
        source = """<canvas version="1.2" fps="30">
          <layer type="outline" version="0.2">
            <param name="bline"><bline type="bline_point" loop="true">
              <entry on="0s, 1s" off="2s">
                <composite type="bline_point">
                  <c1><animated type="vector">
                    <waypoint time="0f"><vector><x>1</x><y>2</y></vector></waypoint>
                    <waypoint time="1s"><vector><x>3</x><y>4</y></vector></waypoint>
                  </animated></c1>
                  <c2><real value="1" /></c2>
                  <c3><real value="0.5" /></c3>
                  <c4><animated type="bool">
                    <waypoint time="0f"><bool value="false" /></waypoint>
                    <waypoint time="1s"><bool value="true" /></waypoint>
                  </animated></c4>
                  <c5><animated type="vector">
                    <waypoint time="0f"><vector><x>0</x><y>1</y></vector></waypoint>
                    <waypoint time="1s"><vector><x>1</x><y>0</y></vector></waypoint>
                  </animated></c5>
                  <c6><vector><x>0</x><y>-1</y></vector></c6>
                </composite>
              </entry>
            </bline></param>
          </layer>
        </canvas>"""

        canvas = parse_sif(source)
        point = canvas.first_child().bline.value.points[0]
        self.assertEqual(point.vertex.data, (1.0, 2.0))
        self.assertFalse(point.split_tangent.data)

        saved = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        self.assertIn('on="0s, 1s" off="2s"', saved)
        self.assertIn('<c1><animated type="vector">', saved)
        self.assertIn('<c4><animated type="bool">', saved)
        self.assertIn('<c5><animated type="vector">', saved)
        reparsed = parse_sif(saved)
        self.assertEqual(
            reparsed.first_child().bline.value.points[0].vertex.data,
            (1.0, 2.0),
        )


if __name__ == "__main__":
    unittest.main()
