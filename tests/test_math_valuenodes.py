import unittest
import xml.etree.ElementTree as ET

from synpyg import Canvas, parse_sif
from synpyg.ref import Ref
from synpyg.value import Real, Vector
from synpyg.valuenode import Add, Reciprocal, Scale, Subtract


class MathValueNodeTests(unittest.TestCase):
    def test_links_and_type(self):
        for node, links in (
            (Add(1.0, 2.0), ["lhs", "rhs", "scalar"]),
            (Subtract(1.0, 2.0), ["lhs", "rhs", "scalar"]),
            (Scale(1.0, 2.0), ["link", "scalar"]),
            (Reciprocal(4.0), ["link", "epsilon", "infinite"]),
        ):
            element = node.to_xml_element(ET)
            self.assertEqual(element.get("type"), "real")
            self.assertEqual([child.tag for child in element], links)

    def test_type_is_inferred(self):
        node = Add(Vector((1.0, 2.0)), (3.0, 4.0))
        self.assertEqual(node.output_type, "vector")

    def test_invalid_types(self):
        with self.assertRaises(ValueError):
            Add(Real(1.0), Vector((1.0, 2.0)))
        with self.assertRaises(ValueError):
            Reciprocal(Vector((1.0, 2.0)))
        with self.assertRaises(ValueError):
            Scale(1.0, Vector((1.0, 2.0)))

    def test_exported_round_trip_and_layer_param(self):
        canvas = Canvas()
        base = canvas.export("base", Real(0.5))
        total = canvas.export("total", Add(Ref(base), 1.0, 2.0))
        double = canvas.export("double", Scale(Ref(total), 2.0))
        canvas.export("inverse", Reciprocal(Ref(double)))
        canvas.export("diff", Subtract(Ref(double), Ref(base)))
        circle = canvas.add_circle_layer("c")
        circle.radius = Ref(double)
        first = ET.tostring(canvas.to_xml_element(ET))
        second = ET.tostring(parse_sif(first).to_xml_element(ET))
        self.assertEqual(first, second)

    def test_param_type_mismatch(self):
        circle = Canvas().add_circle_layer("c")
        with self.assertRaises(ValueError):
            circle.radius = Add((1.0, 2.0), (3.0, 4.0), type="vector")


if __name__ == "__main__":
    unittest.main()
