"""Tests for Synfig's Two-Tone gradient ValueNode."""

import unittest
import xml.etree.ElementTree as ET

from synpyg import parse_sif
from synpyg.animated import Animated
from synpyg.value import Color
from synpyg.valuenode import TwoTone


class TwoToneValueNodeTests(unittest.TestCase):
    def _canvas(self, color1: str, color2: str) -> str:
        return f"""<canvas version="0.1" width="400" height="300" fps="30">
          <layer type="linear_gradient" version="0.0" active="true">
            <param name="gradient">
              <twotone type="gradient">
                <color1>{color1}</color1>
                <color2>{color2}</color2>
              </twotone>
            </param>
          </layer>
        </canvas>"""

    @staticmethod
    def _color(r: float, g: float, b: float, a: float = 1.0) -> str:
        return (
            "<color>"
            f"<r>{r}</r><g>{g}</g><b>{b}</b><a>{a}</a>"
            "</color>"
        )

    def test_twotone_parses_as_gradient_valuenode_and_round_trips(self):
        source = self._canvas(
            self._color(1, 0, 0),
            self._color(0, 0, 1),
        )

        canvas = parse_sif(source)
        node = canvas.first_child().gradient.value

        self.assertIsInstance(node, TwoTone)
        self.assertEqual(node.output_type, "gradient")
        self.assertEqual(list(node.links), ["color1", "color2"])
        self.assertIsInstance(node.links["color1"], Color)
        self.assertIsInstance(node.links["color2"], Color)
        self.assertEqual(node.links["color1"].data, (1.0, 0.0, 0.0, 1.0))
        self.assertEqual(node.links["color2"].data, (0.0, 0.0, 1.0, 1.0))

        saved = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        self.assertIn('<twotone type="gradient">', saved)
        self.assertIn("<color1><color>", saved)
        self.assertIn("<color2><color>", saved)

        reloaded = parse_sif(saved)
        reloaded_node = reloaded.first_child().gradient.value
        self.assertIsInstance(reloaded_node, TwoTone)
        self.assertEqual(reloaded_node.links["color1"].data, (1.0, 0.0, 0.0, 1.0))
        self.assertEqual(reloaded_node.links["color2"].data, (0.0, 0.0, 1.0, 1.0))

    def test_twotone_preserves_animated_color_links(self):
        animated_color = """<animated type="color">
          <waypoint time="0f"><color>
            <r>1</r><g>0</g><b>0</b><a>1</a>
          </color></waypoint>
          <waypoint time="10s"><color>
            <r>0</r><g>1</g><b>0</b><a>1</a>
          </color></waypoint>
        </animated>"""
        source = self._canvas(animated_color, self._color(0, 0, 1))

        node = parse_sif(source).first_child().gradient.value
        self.assertIsInstance(node, TwoTone)
        self.assertIsInstance(node.links["color1"], Animated)
        self.assertIsInstance(node.links["color2"], Color)
        self.assertEqual(node.output_type, "gradient")

        saved = ET.tostring(node.to_xml_element(ET), encoding="unicode")
        self.assertIn('<color1><animated type="color">', saved)
        reparsed = parse_sif(self._canvas(animated_color, self._color(0, 0, 1)))
        self.assertIsInstance(reparsed.first_child().gradient.value.links["color1"], Animated)

    def test_twotone_rejects_a_non_gradient_output_type(self):
        source = self._canvas(self._color(1, 0, 0), self._color(0, 0, 1))
        source = source.replace('twotone type="gradient"', 'twotone type="color"')
        with self.assertRaisesRegex(ValueError, "invalid twotone node"):
            parse_sif(source)


if __name__ == "__main__":
    unittest.main()
