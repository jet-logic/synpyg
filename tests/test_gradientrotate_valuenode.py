"""Tests for Synfig's Gradient Rotate ValueNode."""

import unittest
import xml.etree.ElementTree as ET

from synpyg import Canvas, parse_sif
from synpyg.ref import Ref
from synpyg.value import Gradient, Real
from synpyg.valuenode import GradientRotate


class GradientRotateValueNodeTests(unittest.TestCase):
    def test_typed_links_and_xml_order(self) -> None:
        node = GradientRotate(
            gradient=Gradient([(0, (0, 0, 0, 1)), (1, (1, 1, 1, 1))]),
            offset=-0.2,
        )

        self.assertEqual(node.node_type, "gradient_rotate")
        self.assertEqual(node.output_type, "gradient")
        self.assertIsInstance(node.links["gradient"], Gradient)
        self.assertIsInstance(node.links["offset"], Real)
        self.assertEqual(node.links["offset"].data, -0.2)
        element = node.to_xml_element(ET)
        self.assertEqual(element.get("type"), "gradient")
        self.assertEqual([child.tag for child in element], ["gradient", "offset"])

    def test_noise_layer_gradient_rotate_round_trips(self) -> None:
        source = """<canvas version="0.1" width="300" height="300" fps="12">
          <layer type="noise" active="true" version="0.0">
            <param name="gradient">
              <gradient_rotate type="gradient">
                <gradient><gradient>
                  <color pos="0"><r>0</r><g>0</g><b>0</b><a>0</a></color>
                  <color pos="1"><r>1</r><g>0.5</g><b>0.25</b><a>1</a></color>
                </gradient></gradient>
                <offset><real value="-0.2"/></offset>
              </gradient_rotate>
            </param>
          </layer>
        </canvas>"""

        parsed = parse_sif(source)
        node = parsed.first_child().gradient.value
        self.assertIsInstance(node, GradientRotate)
        self.assertIsInstance(node.links["gradient"], Gradient)
        self.assertEqual(len(node.links["gradient"].stops), 2)
        self.assertAlmostEqual(node.links["offset"].data, -0.2)

        saved = ET.tostring(parsed.to_xml_element(ET), encoding="unicode")
        self.assertIn('<gradient_rotate type="gradient">', saved)
        reparsed = parse_sif(saved)
        saved_node = reparsed.first_child().gradient.value
        self.assertIsInstance(saved_node, GradientRotate)
        self.assertIsInstance(saved_node.links["gradient"], Gradient)
        self.assertAlmostEqual(saved_node.links["offset"].data, -0.2)

    def test_gradient_reference_and_exported_node_round_trip(self) -> None:
        canvas = Canvas()
        base = canvas.export(
            "base_gradient",
            Gradient([(0, (1, 0, 0, 1)), (1, (0, 0, 1, 1))]),
        )
        rotated = GradientRotate(Ref(base), Real(0.25))
        canvas.export("rotated_gradient", rotated)

        first = ET.tostring(canvas.to_xml_element(ET))
        parsed = parse_sif(first)
        node = parsed.defs["rotated_gradient"]
        self.assertIsInstance(node, GradientRotate)
        self.assertIsInstance(node.links["gradient"], Ref)
        self.assertEqual(node.links["gradient"].use, "base_gradient")
        self.assertEqual(node.links["offset"].data, 0.25)
        self.assertEqual(ET.tostring(parsed.to_xml_element(ET)), first)

    def test_rejects_invalid_output_or_link_types(self) -> None:
        with self.assertRaises(ValueError):
            GradientRotate(Gradient([(0, (0, 0, 0, 1))]), 0.1, type="color")
        with self.assertRaises(ValueError):
            GradientRotate(0.5, 0.1)
        with self.assertRaises(ValueError):
            GradientRotate(Gradient([(0, (0, 0, 0, 1))]), (1, 2))


if __name__ == "__main__":
    unittest.main()
