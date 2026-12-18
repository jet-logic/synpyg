"""Regression tests for legacy and opaque SIF value representations."""

import unittest
from xml.etree import ElementTree as ET

from synpyg import parse_sif
from synpyg.value import DashItemList, Spline, Vector


class SIFLegacyCompatibilityTests(unittest.TestCase):
    def round_trip(self, source):
        canvas = parse_sif(source)
        saved = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        reparsed = parse_sif(saved)
        return canvas, saved, reparsed

    def test_unknown_typed_value_nodes_are_preserved_in_typed_params(self):
        source = """<canvas version="1.2">
          <layer type="linear_gradient" version="0.0">
            <param name="p1"><greyed type="vector">
              <link><vector><x>1</x><y>2</y></vector></link>
            </greyed></param>
            <param name="gradient"><repeat_gradient type="gradient">
              <gradient><gradient>
                <color pos="0"><r>0</r><g>0</g><b>0</b><a>1</a></color>
              </gradient></gradient>
              <count><integer value="2" /></count>
            </repeat_gradient></param>
          </layer>
        </canvas>"""

        canvas, saved, reparsed = self.round_trip(source)
        layer = canvas.first_child()
        self.assertEqual(layer.p1.value.output_type, "vector")
        self.assertEqual(layer.gradient.value.output_type, "gradient")
        self.assertIn("<greyed type=\"vector\">", saved)
        self.assertIn("<repeat_gradient type=\"gradient\">", saved)
        self.assertEqual(
            reparsed.first_child().gradient.value.output_type, "gradient"
        )

    def test_legacy_list_of_dash_items_is_parsed_as_dash_item_list(self):
        source = """<canvas version="1.2">
          <layer type="advanced_outline" version="0.3">
            <param name="dilist"><list>
              <dash_item>
                <offset><real value="0.1" /></offset>
                <length><real value="0.2" /></length>
                <side_before><integer value="4" /></side_before>
                <side_after><integer value="4" /></side_after>
              </dash_item>
            </list></param>
          </layer>
        </canvas>"""

        canvas, saved, reparsed = self.round_trip(source)
        items = canvas.first_child().dilist.value
        self.assertIsInstance(items, DashItemList)
        self.assertEqual(len(items.items), 1)
        self.assertAlmostEqual(items.items[0].offset.data, 0.1)
        self.assertIn("<param name=\"dilist\"><list>", saved)
        self.assertEqual(
            reparsed.first_child().dilist.value.items[0].length.data, 0.2
        )

    def test_width_point_lower_and_upper_bounds_are_optional(self):
        source = """<canvas version="1.2">
          <layer type="advanced_outline" version="0.3">
            <param name="wplist"><wplist type="width_point">
              <entry><composite type="width_point">
                <position><real value="0.25" /></position>
                <width><real value="2" /></width>
                <side_before><integer value="0" /></side_before>
                <side_after><integer value="1" /></side_after>
              </composite></entry>
            </wplist></param>
          </layer>
        </canvas>"""

        canvas, saved, reparsed = self.round_trip(source)
        point = canvas.first_child().wplist.value.points[0]
        self.assertEqual(point.lower_bound.data, 0.0)
        self.assertEqual(point.upper_bound.data, 1.0)
        self.assertIn("<lower_bound>", saved)
        self.assertIn("<upper_bound>", saved)
        self.assertEqual(
            reparsed.first_child().wplist.value.points[0].upper_bound.data, 1.0
        )

    def test_referenced_bline_vertex_value_node_tangent_and_empty_entry(self):
        source = """<canvas version="1.2">
          <layer type="outline" version="0.3">
            <param name="bline"><bline type="bline_point" loop="true">
              <entry><composite type="bline_point" point=":named-vertex">
                <width><real value="1" /></width>
                <origin><real value="0.5" /></origin>
                <split><bool value="true" /></split>
                <t1><scale type="vector">
                  <link><radial_composite type="vector">
                    <radius><real value="2" /></radius>
                    <theta><angle value="45" /></theta>
                  </radial_composite></link>
                  <scalar><real value="1" /></scalar>
                </scale></t1>
                <t2><radial_composite type="vector">
                  <radius><real value="1" /></radius>
                  <theta><angle value="90" /></theta>
                </radial_composite></t2>
              </composite></entry>
              <entry />
            </bline></param>
          </layer>
        </canvas>"""

        canvas, saved, reparsed = self.round_trip(source)
        spline = canvas.first_child().bline.value
        self.assertIsInstance(spline, Spline)
        self.assertEqual(len(spline.points), 2)
        self.assertEqual(spline.points[0].vertex.data, (0.0, 0.0))
        self.assertIn('point=":named-vertex"', saved)
        self.assertIn('<scale type="vector">', saved)
        self.assertIn("<entry />", saved)
        self.assertEqual(len(reparsed.first_child().bline.value.points), 2)

    def test_greyed_legacy_bline_point_is_decoded_and_round_trips(self):
        source = """<canvas version="1.2">
          <layer type="outline" version="0.3">
            <param name="bline"><bline type="bline_point" loop="true">
              <entry><greyed type="bline_point">
                <link><bline_point>
                  <vertex><vector><x>3</x><y>4</y></vector></vertex>
                  <t1><vector><x>1</x><y>2</y></vector></t1>
                  <width><real value="1.25" /></width>
                  <origin><real value="0.25" /></origin>
                </bline_point></link>
              </greyed></entry>
            </bline></param>
          </layer>
        </canvas>"""

        canvas, saved, reparsed = self.round_trip(source)
        point = canvas.first_child().bline.value.points[0]
        self.assertEqual(point.vertex.data, (3.0, 4.0))
        self.assertEqual(point.tangent1.data, (1.0, 2.0))
        self.assertEqual(point.tangent2.data, (1.0, 2.0))
        self.assertEqual(point.width.data, 1.25)
        self.assertEqual(point.origin.data, 0.25)
        self.assertFalse(point.split_tangent.data)
        self.assertIn('<greyed type="bline_point">', saved)

        restored = reparsed.first_child().bline.value.points[0]
        self.assertEqual(restored.vertex.data, (3.0, 4.0))
        self.assertEqual(restored.tangent1.data, (1.0, 2.0))

        # Editing the point intentionally replaces the preserved source node
        # with the model's ordinary editable BLinePoint representation.
        point.vertex = Vector((9, 8))
        edited = canvas.to_xml_element(ET)
        self.assertIsNotNone(
            edited.find("layer/param[@name='bline']/bline/entry/composite")
        )
        self.assertIsNone(
            edited.find("layer/param[@name='bline']/bline/entry/greyed")
        )

    def test_referenced_radial_composite_bline_vertex_is_preserved(self):
        source = """<canvas version="1.2">
          <defs>
            <real id="radius" value="2" />
            <angle id="theta" value="45" />
          </defs>
          <layer type="outline" version="0.3">
            <param name="bline"><bline type="bline_point">
              <entry><composite type="bline_point">
                <point><radial_composite type="vector"
                  radius=":radius" theta=":theta" /></point>
                <width><real value="1" /></width>
                <origin><real value="0.5" /></origin>
                <split><bool value="false" /></split>
                <t1><vector><x>0</x><y>0</y></vector></t1>
              </composite></entry>
            </bline></param>
          </layer>
        </canvas>"""

        canvas, saved, reparsed = self.round_trip(source)
        point = canvas.first_child().bline.value.points[0]
        self.assertEqual(point.vertex.data, (0.0, 0.0))
        self.assertIn('<radial_composite type="vector"', saved)
        self.assertIn('radius=":radius"', saved)
        self.assertIn('theta=":theta"', saved)
        restored = reparsed.first_child().bline.value.points[0]
        self.assertEqual(restored.vertex.data, (0.0, 0.0))

    def test_legacy_vector_in_bline_param_is_preserved_as_raw_xml(self):
        source = """<canvas version="1.2">
          <layer type="region" version="0.1">
            <param name="bline"><vector guid="legacy-bline-placeholder">
              <x>0</x><y>0</y>
            </vector></param>
          </layer>
        </canvas>"""

        canvas, saved, reparsed = self.round_trip(source)
        prop = canvas.first_child().bline
        self.assertIsNone(prop.value)
        self.assertIn('<param name="bline"><vector guid="legacy-bline-placeholder">', saved)
        self.assertIsNone(reparsed.first_child().bline.value)

    def test_exported_reference_alias_is_preserved(self):
        source = """<canvas version="1.2">
          <defs>
            <color id="frame-color">
              <r>1</r><g>0.5</g><b>0.25</b><a>1</a>
            </color>
            <reference type="color" link="frame-color" id="spiralcolor" />
          </defs>
        </canvas>"""

        canvas, saved, reparsed = self.round_trip(source)
        alias = canvas.defs["spiralcolor"]
        self.assertEqual(alias.output_type, "color")
        self.assertIn('<reference type="color" link="frame-color" id="spiralcolor"', saved)
        self.assertEqual(reparsed.defs["spiralcolor"].output_type, "color")


if __name__ == "__main__":
    unittest.main()
