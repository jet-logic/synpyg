"""Tests for Synfig Stripes and Composite ValueNodes."""

import unittest
import xml.etree.ElementTree as ET

from synpyg import Canvas, parse_sif
from synpyg.ref import Ref
from synpyg.value import Angle, Boolean, BonePair, Color, Integer, Real, Vector
from synpyg.valuenode import Composite, RadialComposite, Stripes
from synpyg.xmlio import SIFParseError


class StripesValueNodeTests(unittest.TestCase):
    def test_native_type_link_types_and_xml_order(self):
        node = Stripes(
            color1=(0.1, 0.2, 0.3, 1),
            color2=(0.9, 0.8, 0.7, 1),
            stripes=12,
            width=0.35,
        )

        self.assertEqual(node.node_type, "stripes")
        self.assertEqual(node.output_type, "gradient")
        self.assertIsInstance(node.links["color1"], Color)
        self.assertIsInstance(node.links["color2"], Color)
        self.assertIsInstance(node.links["stripes"], Integer)
        self.assertIsInstance(node.links["width"], Real)
        self.assertEqual(
            [child.tag for child in node.to_xml_element(ET)],
            ["color1", "color2", "stripes", "width"],
        )

    def test_exported_stripes_node_round_trips(self):
        canvas = Canvas()
        canvas.export(
            "stripe_gradient",
            Stripes((0, 0, 0, 1), (1, 1, 1, 1), 8, 0.5),
        )
        first = ET.tostring(canvas.to_xml_element(ET))
        parsed = parse_sif(first)
        node = parsed.defs["stripe_gradient"]
        self.assertIsInstance(node, Stripes)
        self.assertEqual(node.output_type, "gradient")
        self.assertEqual(node.links["stripes"].data, 8)
        self.assertEqual(node.links["width"].data, 0.5)
        self.assertEqual(ET.tostring(parsed.to_xml_element(ET)), first)

    def test_legacy_stripes_without_width_load_and_round_trip(self):
        source = """<canvas version="0.1" width="400" height="300" fps="30">
          <layer type="conical_gradient" version="0.1">
            <param name="gradient"><stripes type="gradient">
              <color1><color><r>1</r><g>0</g><b>0</b><a>1</a></color></color1>
              <color2><color><r>1</r><g>1</g><b>1</b><a>1</a></color></color2>
              <stripes><integer value="16"/></stripes>
            </stripes></param>
          </layer>
        </canvas>"""

        parsed = parse_sif(source)
        node = parsed.first_child().gradient.value
        self.assertIsInstance(node, Stripes)
        self.assertEqual(node.output_type, "gradient")
        self.assertEqual(list(node.links), ["color1", "color2", "stripes"])
        self.assertEqual(node.links["stripes"].data, 16)

        saved = ET.tostring(parsed.to_xml_element(ET), encoding="unicode")
        self.assertIn('<stripes type="gradient">', saved)
        self.assertNotIn("<width>", saved)
        reparsed = parse_sif(saved)
        self.assertEqual(
            list(reparsed.first_child().gradient.value.links),
            ["color1", "color2", "stripes"],
        )

    def test_rejects_wrong_link_types_and_output_type(self):
        with self.assertRaises(ValueError):
            Stripes((0, 0, 0, 1), (1, 1, 1, 1), Real(4), 0.5)
        with self.assertRaises(ValueError):
            Stripes((0, 0, 0, 1), (1, 1, 1, 1), 4, 0.5, type="color")


class CompositeValueNodeTests(unittest.TestCase):
    def test_composite_component_schemas_and_link_types(self):
        cases = (
            (
                "color",
                dict(r=0.1, g=0.2, b=0.3, a=1.0),
                ["r", "g", "b", "a"],
                (Real, Real, Real, Real),
            ),
            (
                "vector",
                dict(x=1.5, y=-2.5),
                ["x", "y"],
                (Real, Real),
            ),
            (
                "segment",
                dict(p1=(0, 0), t1=(1, 0), p2=(2, 2), t2=(0, 1)),
                ["p1", "t1", "p2", "t2"],
                (Vector, Vector, Vector, Vector),
            ),
            (
                "bline_point",
                dict(point=(1, 2), width=2, origin=0.25, split=True,
                     t1=(1, 0), t2=(0, 1)),
                ["point", "width", "origin", "split", "t1", "t2"],
                (Vector, Real, Real, Boolean, Vector, Vector),
            ),
            (
                "transformation",
                dict(offset=(1, 2), angle=30, skew_angle=10, scale=(2, 3)),
                ["offset", "angle", "skew_angle", "scale"],
                (Vector, Angle, Angle, Vector),
            ),
            (
                "width_point",
                dict(position=0.1, width=2, side_before=1, side_after=2,
                     lower_bound=0, upper_bound=1),
                [
                    "position", "width", "side_before", "side_after",
                    "lower_bound", "upper_bound",
                ],
                (Real, Real, Integer, Integer, Real, Real),
            ),
            (
                "dash_item",
                dict(offset=0.1, length=0.2, side_before=4, side_after=4),
                ["offset", "length", "side_before", "side_after"],
                (Real, Real, Integer, Integer),
            ),
        )

        for value_type, links, names, value_classes in cases:
            with self.subTest(value_type=value_type):
                node = Composite(type=value_type, **links)
                self.assertEqual(node.output_type, value_type)
                element = node.to_xml_element(ET)
                self.assertEqual(element.tag, "composite")
                self.assertEqual(element.get("type"), value_type)
                self.assertEqual([child.tag for child in element], names)
                for name, expected in zip(names, value_classes):
                    self.assertIsInstance(node.links[name], expected)

        point = Composite(
            type="bline_point", point=(0, 0), width=1, origin=0.5,
            split=False, t1=(0, 0), t2=(0, 0),
            split_radius=True, split_angle=False,
        )
        self.assertEqual(
            [child.tag for child in point.to_xml_element(ET)],
            [
                "point", "width", "origin", "split", "t1", "t2",
                "split_radius", "split_angle",
            ],
        )

    def test_all_composite_types_round_trip_through_defs(self):
        nodes = {
            "color": Composite(type="color", r=0.1, g=0.2, b=0.3, a=1),
            "vector": Composite(type="vector", x=1, y=2),
            "segment": Composite(
                type="segment", p1=(0, 0), t1=(1, 0), p2=(2, 2), t2=(0, 1)
            ),
            "point": Composite(
                type="bline_point", point=(1, 2), width=2, origin=0.5,
                split=False, t1=(1, 0), t2=(1, 0)
            ),
            "transform": Composite(
                type="transformation", offset=(1, 2), angle=30,
                skew_angle=5, scale=(2, 3)
            ),
            "width_point": Composite(
                type="width_point", position=0.25, width=1.5,
                side_before=0, side_after=1, lower_bound=0, upper_bound=1
            ),
            "dash_item": Composite(
                type="dash_item", offset=0.1, length=0.2,
                side_before=4, side_after=4
            ),
        }
        canvas = Canvas()
        for name, node in nodes.items():
            canvas.export(name, node)

        first = ET.tostring(canvas.to_xml_element(ET))
        parsed = parse_sif(first)
        for name, original in nodes.items():
            with self.subTest(name=name):
                actual = parsed.defs[name]
                self.assertIsInstance(actual, Composite)
                self.assertEqual(actual.output_type, original.output_type)
        self.assertEqual(ET.tostring(parsed.to_xml_element(ET)), first)

    def test_composite_link_references_round_trip(self):
        node = Composite(type="vector", x=Ref("other.sif#x"), y=2)
        element = node.to_xml_element(ET)
        self.assertEqual(element.find("x").get("use"), "other.sif#x")
        self.assertEqual(element.find("y/real").get("value"), "2")

        source = (
            '<canvas version="1.2" width="10" height="10" fps="24">'
            '<defs><composite id="vector" type="vector">'
            '<x use="other.sif#x"/><y><real value="2"/></y>'
            '</composite></defs></canvas>'
        )
        parsed = parse_sif(source)
        actual = parsed.defs["vector"]
        self.assertIsInstance(actual.links["x"], Ref)
        self.assertEqual(actual.links["x"].use, "other.sif#x")

    def test_bone_pair_composite_remains_a_constant_value(self):
        xml = (
            '<canvas version="1.2" width="10" height="10" fps="24">'
            '<defs><composite id="pair" type="pair_bone_object_bone_object">'
            '<first><bone type="bone_object" guid="bone-a"/></first>'
            '<second><bone type="bone_object" guid="bone-b"/></second>'
            '</composite></defs></canvas>'
        )
        parsed = parse_sif(xml)
        pair = parsed.defs["pair"]
        self.assertIsInstance(pair, BonePair)
        self.assertEqual(pair.type_name, "pair_bone_object_bone_object")

    def test_unsupported_type_or_missing_component_is_rejected(self):
        with self.assertRaises(ValueError):
            Composite(type="not_a_synfig_type", something=1)
        with self.assertRaises(ValueError):
            Composite(type="vector", x=1)

        xml = (
            '<canvas version="1.2" width="10" height="10" fps="24">'
            '<defs><composite id="bad" type="not_a_synfig_type"/></defs></canvas>'
        )
        with self.assertRaises(SIFParseError):
            parse_sif(xml)


class RadialCompositeValueNodeTests(unittest.TestCase):
    def test_vector_radial_composite_schema_and_round_trip(self):
        node = RadialComposite(type="vector", radius=1.5, theta=45)
        self.assertEqual(node.node_type, "radial_composite")
        self.assertEqual(node.output_type, "vector")
        self.assertEqual(list(node.links), ["radius", "theta"])
        self.assertIsInstance(node.links["radius"], Real)
        self.assertIsInstance(node.links["theta"], Angle)

        canvas = Canvas()
        canvas.export("polar", node)
        source = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        parsed = parse_sif(source)
        loaded = parsed.defs["polar"]
        self.assertIsInstance(loaded, RadialComposite)
        self.assertEqual(loaded.output_type, "vector")
        self.assertEqual(
            ET.tostring(parsed.to_xml_element(ET), encoding="unicode"), source
        )

    def test_color_radial_composite_component_schema(self):
        node = RadialComposite(
            type="color", luma=0.5, saturation=0.75, hue=120, alpha=1.0
        )
        self.assertEqual(node.output_type, "color")
        self.assertEqual(
            list(node.links), ["luma", "saturation", "hue", "alpha"]
        )
        self.assertIsInstance(node.links["hue"], Angle)


if __name__ == "__main__":
    unittest.main()
