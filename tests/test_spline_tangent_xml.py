"""Regression tests for the alternate BLine tangent XML representation."""

import unittest
from xml.etree import ElementTree as ET

from synpyg import parse_sif
from synpyg.value import Spline


class SplineTangentXMLTests(unittest.TestCase):
    def test_direct_vector_tangents_load_and_round_trip(self):
        source = """<canvas version="0.7" width="128" height="128" fps="30">
          <layer type="outline" version="0.2">
            <param name="bline">
              <bline type="bline_point" loop="false">
                <entry><composite type="bline_point">
                  <point><vector><x>-0.890625</x><y>0.765625</y></vector></point>
                  <width><real value="0"/></width>
                  <origin><real value="0.5"/></origin>
                  <split><bool value="false"/></split>
                  <t1><vector><x>1.09375</x><y>1</y></vector></t1>
                  <t2><vector><x>1.09375</x><y>1</y></vector></t2>
                </composite></entry>
                <entry><composite type="bline_point">
                  <point><vector><x>0</x><y>0</y></vector></point>
                  <width><real value="9.40629407"/></width>
                  <origin><real value="0.472866565"/></origin>
                  <split><bool value="false"/></split>
                  <t1><vector><x>0.2197851539</x><y>-0.9105731249</y></vector></t1>
                  <t2><vector><x>0.2197851539</x><y>-0.9105731249</y></vector></t2>
                </composite></entry>
                <entry><composite type="bline_point">
                  <point><vector><x>0.890625</x><y>-0.8125</y></vector></point>
                  <width><real value="0"/></width>
                  <origin><real value="0.5"/></origin>
                  <split><bool value="false"/></split>
                  <t1><vector><x>1.65625</x><y>0.765625</y></vector></t1>
                  <t2><vector><x>1.65625</x><y>0.765625</y></vector></t2>
                </composite></entry>
              </bline>
            </param>
          </layer>
        </canvas>"""

        parsed = parse_sif(source)
        bline = parsed.first_child().bline.value
        self.assertIsInstance(bline, Spline)
        self.assertEqual(len(bline.points), 3)
        self.assertEqual(bline.points[0].tangent1.data, (1.09375, 1.0))
        self.assertEqual(bline.points[1].tangent1.data, (0.2197851539, -0.9105731249))
        self.assertEqual(bline.points[2].tangent2.data, (1.65625, 0.765625))

        saved = ET.tostring(parsed.to_xml_element(ET), encoding="unicode")
        self.assertIn("<t1><vector>", saved)
        # Preserve t2 when it was explicitly present in the source, even when
        # split=false. Some Synfig files keep both handles in that state.
        self.assertEqual(saved.count("<t2><vector>"), 3)
        reparsed = parse_sif(saved)
        reparsed_points = reparsed.first_child().bline.value.points
        self.assertEqual(
            [point.tangent1.data for point in reparsed_points],
            [point.tangent1.data for point in bline.points],
        )
        self.assertEqual(
            [point.tangent2.data for point in reparsed_points],
            [point.tangent2.data for point in bline.points],
        )

    def test_legacy_positional_bline_point_loads_and_round_trips(self):
        source = """<canvas version="0.7" width="128" height="128" fps="24">
          <layer type="outline" version="0.2">
            <param name="bline">
              <bline type="bline_point" loop="true">
                <entry><composite type="bline_point">
                  <c1><vector><x>1</x><y>2</y></vector></c1>
                  <c2><real value="1.25"/></c2>
                  <c3><real value="0.375"/></c3>
                  <c4><bool value="false"/></c4>
                  <c5><radial_composite type="vector">
                    <c0><real value="2"/></c0>
                    <c1><angle value="90"/></c1>
                  </radial_composite></c5>
                  <c6><radial_composite type="vector">
                    <c0><real value="3"/></c0>
                    <c1><angle value="-90"/></c1>
                  </radial_composite></c6>
                </composite></entry>
              </bline>
            </param>
          </layer>
        </canvas>"""

        parsed = parse_sif(source)
        bline = parsed.first_child().bline.value
        self.assertTrue(bline.loop)
        self.assertEqual(len(bline.points), 1)
        point = bline.points[0]
        self.assertEqual(point.vertex.data, (1.0, 2.0))
        self.assertEqual(point.width.data, 1.25)
        self.assertEqual(point.origin.data, 0.375)
        self.assertFalse(point.split_tangent.data)
        self.assertAlmostEqual(point.tangent1.data[0], 0.0, places=7)
        self.assertAlmostEqual(point.tangent1.data[1], 2.0)
        self.assertAlmostEqual(point.tangent2.data[0], 0.0, places=7)
        self.assertAlmostEqual(point.tangent2.data[1], -3.0)

        saved = ET.tostring(parsed.to_xml_element(ET), encoding="unicode")
        self.assertIn("<point><vector>", saved)
        self.assertIn("<t1><radial_composite", saved)
        self.assertIn("<radius><real", saved)
        reparsed = parse_sif(saved)
        loaded = reparsed.first_child().bline.value.points[0]
        self.assertEqual(loaded.vertex.data, point.vertex.data)
        self.assertEqual(loaded.tangent1.data, point.tangent1.data)
        self.assertEqual(loaded.tangent2.data, point.tangent2.data)

    def test_radial_composite_tangents_load_and_round_trip(self):
        source = """<canvas version="0.7" width="128" height="128" fps="24">
          <layer type="outline" version="0.2">
            <param name="bline">
              <bline type="bline_point" loop="false">
                <entry><composite type="bline_point">
                  <point><vector><x>-0.25</x><y>0.375</y></vector></point>
                  <width><real value="1"/></width>
                  <origin><real value="0.5"/></origin>
                  <split><bool value="false"/></split>
                  <t1><radial_composite type="vector">
                    <radius><real value="1.5"/></radius>
                    <theta><angle value="0"/></theta>
                  </radial_composite></t1>
                  <t2><radial_composite type="vector">
                    <radius><real value="2.25"/></radius>
                    <theta><angle value="0"/></theta>
                  </radial_composite></t2>
                </composite></entry>
                <entry><composite type="bline_point">
                  <point><vector><x>0.375</x><y>-0.25</y></vector></point>
                  <width><real value="1"/></width>
                  <origin><real value="0.5"/></origin>
                  <split><bool value="false"/></split>
                  <t1><radial_composite type="vector">
                    <radius><real value="1.5"/></radius>
                    <theta><angle value="-90"/></theta>
                  </radial_composite></t1>
                  <t2><radial_composite type="vector">
                    <radius><real value="2.25"/></radius>
                    <theta><angle value="-90"/></theta>
                  </radial_composite></t2>
                </composite></entry>
              </bline>
            </param>
          </layer>
        </canvas>"""

        parsed = parse_sif(source)
        points = parsed.first_child().bline.value.points
        self.assertEqual(len(points), 2)
        self.assertAlmostEqual(points[0].tangent1.data[0], 1.5)
        self.assertAlmostEqual(points[0].tangent1.data[1], 0.0)
        self.assertAlmostEqual(points[0].tangent2.data[0], 2.25)
        self.assertAlmostEqual(points[1].tangent1.data[0], 0.0)
        self.assertAlmostEqual(points[1].tangent1.data[1], -1.5)
        self.assertAlmostEqual(points[1].tangent2.data[1], -2.25)

        saved = ET.tostring(parsed.to_xml_element(ET), encoding="unicode")
        self.assertEqual(saved.count("<radial_composite type=\"vector\">"), 4)
        # The original two-handle shape is retained, despite split=false.
        self.assertEqual(saved.count("<t2><radial_composite"), 2)
        reparsed = parse_sif(saved)
        reparsed_points = reparsed.first_child().bline.value.points
        self.assertEqual(
            [point.tangent2.data for point in reparsed_points],
            [point.tangent2.data for point in points],
        )


if __name__ == "__main__":
    unittest.main()
