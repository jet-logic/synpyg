"""Tests for Synfig's Gradient Color ValueNode."""

import unittest
import xml.etree.ElementTree as ET

from synpyg import Canvas, parse_sif
from synpyg.ref import Ref
from synpyg.value import Boolean, Gradient, Real
from synpyg.valuenode import GradientColor, Reciprocal, Scale


class GradientColorValueNodeTests(unittest.TestCase):
    def test_typed_links_and_xml_order(self) -> None:
        node = GradientColor(
            gradient=Gradient([(0, (0, 0, 0, 1)), (1, (1, 1, 1, 1))]),
            index=0.5,
            loop=True,
        )

        self.assertEqual(node.node_type, "gradientcolor")
        self.assertEqual(node.output_type, "color")
        self.assertIsInstance(node.links["gradient"], Gradient)
        self.assertIsInstance(node.links["index"], Real)
        self.assertIsInstance(node.links["loop"], Boolean)
        self.assertEqual(
            [child.tag for child in node.to_xml_element(ET)],
            ["gradient", "index", "loop"],
        )

    def test_nested_index_value_nodes_and_external_references_round_trip(self) -> None:
        source = """<canvas version="0.7" width="128" height="128" fps="24">
          <defs>
            <real id="to" value="5"/>
            <duplicate type="real" id="Index 1" to="to">
              <from><real value="0"/></from>
              <step><real value="1"/></step>
            </duplicate>
          </defs>
          <layer type="PasteCanvas" version="0.1">
            <param name="canvas">
              <canvas width="200" height="200">
                <layer type="region" version="0.1">
                  <param name="color">
                    <gradientcolor type="color">
                      <gradient><gradient>
                        <color pos="0.159763"><r>1</r><g>1</g><b>1</b><a>1</a></color>
                        <color pos="1"><r>0.17</r><g>0.35</g><b>0.63</b><a>1</a></color>
                      </gradient></gradient>
                      <index>
                        <scale type="real" scalar=":Index 1">
                          <link>
                            <reciprocal type="real" link=":to">
                              <epsilon><real value="0.000001"/></epsilon>
                              <infinite><real value="999999"/></infinite>
                            </reciprocal>
                          </link>
                        </scale>
                      </index>
                      <loop><bool value="false"/></loop>
                    </gradientcolor>
                  </param>
                </layer>
              </canvas>
            </param>
          </layer>
        </canvas>"""

        parsed = parse_sif(source)
        nested = parsed.first_child().canvas.value
        node = nested.first_child().color.value
        self.assertIsInstance(node, GradientColor)
        self.assertIsInstance(node.links["gradient"], Gradient)
        self.assertEqual(len(node.links["gradient"].stops), 2)
        self.assertIsInstance(node.links["index"], Scale)
        scale = node.links["index"]
        self.assertIsInstance(scale.links["link"], Reciprocal)
        self.assertIsInstance(scale.links["scalar"], Ref)
        self.assertEqual(scale.links["scalar"].use, ":Index 1")
        self.assertIsInstance(scale.links["link"].links["link"], Ref)
        self.assertEqual(scale.links["link"].links["link"].use, ":to")
        self.assertIsInstance(node.links["loop"], Boolean)

        saved = ET.tostring(parsed.to_xml_element(ET), encoding="unicode")
        self.assertIn("<gradientcolor type=\"color\">", saved)
        reparsed = parse_sif(saved)
        saved_node = reparsed.first_child().canvas.value.first_child().color.value
        self.assertIsInstance(saved_node, GradientColor)
        self.assertIsInstance(saved_node.links["index"], Scale)
        self.assertIsInstance(saved_node.links["index"].links["link"], Reciprocal)

    def test_legacy_gradientcolor_without_loop_is_preserved(self) -> None:
        source = """<canvas version="0.7" width="10" height="10" fps="24">
          <layer type="region" version="0.1">
            <param name="color"><gradientcolor type="color">
              <gradient><gradient><color pos="0"><r>0</r><g>0</g><b>0</b><a>1</a></color></gradient></gradient>
              <index><real value="0.5"/></index>
            </gradientcolor></param>
          </layer>
        </canvas>"""

        parsed = parse_sif(source)
        node = parsed.first_child().color.value
        self.assertIsInstance(node, GradientColor)
        self.assertEqual(list(node.links), ["gradient", "index"])
        saved = ET.tostring(parsed.to_xml_element(ET), encoding="unicode")
        self.assertNotIn("<loop>", saved)
        self.assertEqual(
            list(parse_sif(saved).first_child().color.value.links),
            ["gradient", "index"],
        )

    def test_exported_gradientcolor_round_trips_through_defs(self) -> None:
        canvas = Canvas()
        node = GradientColor(
            Gradient([(0, (1, 0, 0, 1)), (1, (0, 0, 1, 1))]),
            Real(0.25),
            False,
        )
        canvas.export("picked_color", node)
        source = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        parsed = parse_sif(source)
        self.assertIsInstance(parsed.defs["picked_color"], GradientColor)
        self.assertEqual(parsed.defs["picked_color"].output_type, "color")


if __name__ == "__main__":
    unittest.main()
