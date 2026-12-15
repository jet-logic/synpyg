import unittest
import xml.etree.ElementTree as ET

from synpyg import Canvas, parse_sif
from synpyg.ref import Ref
from synpyg.value import Angle, Boolean, Real, Vector
from synpyg.valuenode import (
    And,
    Atan2,
    Compare,
    Cos,
    DotProduct,
    Exp,
    Logarithm,
    Not,
    Or,
    Power,
    Range,
    Sine,
    VectorAngle,
    VectorLength,
    VectorX,
    VectorY,
)
from synpyg.xmlio import SIFParseError

# node factory, XML tag, output type, link names in XML order
CASES = [
    (lambda: Exp(), "exp", "real", ["exp", "scale"]),
    (lambda: Sine(), "sine", "real", ["angle", "amp"]),
    (lambda: Cos(), "cos", "real", ["angle", "amp"]),
    (lambda: Atan2(), "atan2", "angle", ["x", "y"]),
    (lambda: Logarithm(2.0), "logarithm", "real", ["link", "epsilon", "infinite"]),
    (lambda: Power(2.0), "power", "real", ["base", "power", "epsilon", "infinite"]),
    (lambda: Range(0.5, 0.0, 1.0), "range", "real", ["min", "max", "link"]),
    (lambda: Range(5, 0, 10, type="integer"), "range", "integer", ["min", "max", "link"]),
    (lambda: Range(90, 0, 180, type="angle"), "range", "angle", ["min", "max", "link"]),
    (lambda: Range(2, 0, 4, type="time"), "range", "time", ["min", "max", "link"]),
    (lambda: DotProduct((1, 0), (0, 1)), "dotproduct", "real", ["lhs", "rhs"]),
    (lambda: DotProduct((1, 0), (0, 1), type="angle"), "dotproduct", "angle", ["lhs", "rhs"]),
    (lambda: VectorLength((3, 4)), "vectorlength", "real", ["vector"]),
    (lambda: VectorAngle((0, 1)), "vectorangle", "angle", ["vector"]),
    (lambda: VectorX((1, 2)), "vectorx", "real", ["vector"]),
    (lambda: VectorY((1, 2)), "vectory", "real", ["vector"]),
    (lambda: And(True, False), "and", "bool", ["link1", "link2"]),
    (lambda: Or(True, False), "or", "bool", ["link1", "link2"]),
    (lambda: Not(True), "not", "bool", ["link"]),
    (lambda: Compare(1.0, 2.0, less=True), "compare", "bool",
     ["lhs", "rhs", "greater", "equal", "less"]),
]


class MathLogicNodeTests(unittest.TestCase):
    def test_xml_tag_type_and_link_order(self):
        for make, tag, out, links in CASES:
            with self.subTest(tag=tag, out=out):
                node = make()
                element = node.to_xml_element(ET)
                self.assertEqual(element.tag, tag)
                self.assertEqual(element.get("type"), out)
                self.assertEqual(node.output_type, out)
                self.assertEqual([child.tag for child in element], links)

    def test_defaults_follow_synfig(self):
        self.assertEqual(Exp().links["exp"].data, 0.0)
        self.assertEqual(Exp().links["scale"].data, 1.0)
        self.assertEqual(Sine().links["angle"].data, 90.0)
        self.assertEqual(Cos().links["angle"].data, 0.0)
        self.assertEqual(Logarithm(1.0).links["epsilon"].data, 0.000001)
        self.assertEqual(Logarithm(1.0).links["infinite"].data, 999999.0)
        power = Power(2.0)
        self.assertEqual(power.links["power"].data, 1.0)
        self.assertEqual(power.links["infinite"].data, 999999.0)

    def test_raw_values_are_wrapped_with_the_link_type(self):
        self.assertIsInstance(Sine(45).links["angle"], Angle)
        self.assertIsInstance(Sine(45).links["amp"], Real)
        self.assertIsInstance(VectorX((1, 2)).links["vector"], Vector)
        self.assertIsInstance(Not(True).links["link"], Boolean)
        self.assertIsInstance(Compare(1, 2).links["greater"], Boolean)

    def test_link_type_mismatch(self):
        for make in (
            lambda: Sine(Real(1.0)),              # angle link given a real
            lambda: Exp(Angle(1.0)),              # real link given an angle
            lambda: VectorLength(Real(1.0)),      # vector link given a real
            lambda: And(Real(1.0), True),         # bool link given a real
            lambda: Compare(Boolean(True), 1.0),  # real link given a bool
            lambda: Range(Real(1.0), 0, Angle(3)),  # mixed range types
        ):
            with self.subTest():
                with self.assertRaises(ValueError):
                    make()

    def test_raw_values_of_the_wrong_kind_are_rejected(self):
        with self.assertRaises(ValueError):
            And(1, True)  # ints are not bools
        with self.assertRaises(ValueError):
            Exp(True)  # bools are not reals

    def test_output_type_is_checked(self):
        with self.assertRaises(ValueError):
            Exp(type="angle")
        with self.assertRaises(ValueError):
            Atan2(type="real")
        with self.assertRaises(ValueError):
            DotProduct((1, 0), (0, 1), type="vector")
        with self.assertRaises(ValueError):
            Range(1, 0, 2, type="vector")
        with self.assertRaises(ValueError):
            Not(True, type="real")

    def test_nodes_nest_and_accept_refs(self):
        inner = Compare(Sine(30), 0.25, greater=True)
        outer = Not(inner)
        self.assertEqual(outer.output_type, "bool")
        self.assertIs(outer.links["link"], inner)
        ref = Ref("elsewhere.sif#x")
        node = Sine(ref, ref)  # an unresolved use string is accepted
        self.assertIs(node.links["angle"], ref)
        with self.assertRaises(ValueError):
            And(Sine(), True)  # a real-valued node on a bool link

    def test_layer_params_check_the_output_type(self):
        canvas = Canvas()
        circle = canvas.add_circle_layer("c")
        circle.radius = Sine(30, 2.0)
        circle.invert = Not(Compare(1.0, 2.0, less=True))
        rotate = canvas.add_rotate_layer("r")
        rotate.amount = Atan2(1.0, 1.0)
        with self.assertRaises(ValueError):
            circle.radius = Atan2()
        with self.assertRaises(ValueError):
            circle.invert = Exp()
        with self.assertRaises(ValueError):
            rotate.amount = VectorLength((1, 1))

    def test_exported_round_trip(self):
        canvas = Canvas()
        vec = canvas.export("vec", Vector((3.0, 4.0)))
        length = canvas.export("length", VectorLength(Ref(vec)))
        wave = canvas.export("wave", Sine(Atan2(Ref(length), 1.0), Ref(length)))
        flag = canvas.export("flag", Compare(Ref(wave), 0.0, greater=True, equal=True))
        canvas.export("both", And(Ref(flag), Or(Not(Ref(flag)), True)))
        canvas.export("exp", Exp(Logarithm(Power(Ref(length), 2.0)), 3.0))
        canvas.export("clamp", Range(Ref(wave), -1.0, 1.0))
        canvas.export("dot", DotProduct(Ref(vec), (1.0, 0.0), type="angle"))
        canvas.export("cos", Cos(VectorAngle(Ref(vec)), VectorX(Ref(vec))))
        canvas.export("y", VectorY(Ref(vec)))
        circle = canvas.add_circle_layer("c")
        circle.radius = Ref(wave)
        circle.invert = Ref(flag)
        first = ET.tostring(canvas.to_xml_element(ET))
        parsed = parse_sif(first)
        second = ET.tostring(parsed.to_xml_element(ET))
        self.assertEqual(first, second)

    def test_parse_reads_each_node_type(self):
        for make, tag, out, _ in CASES:
            with self.subTest(tag=tag, out=out):
                canvas = Canvas()
                canvas.export("n", make())
                parsed = parse_sif(ET.tostring(canvas.to_xml_element(ET)))
                element = parsed.to_xml_element(ET).find(f".//{tag}")
                self.assertIsNotNone(element)
                self.assertEqual(element.get("type"), out)

    def test_parse_rejects_bad_documents(self):
        def doc(body):
            return (
                '<canvas version="1.0" width="480" height="270" fps="24">'
                f"<defs>{body}</defs></canvas>"
            )

        bad = [
            '<sine id="s" type="angle"><angle><angle value="0"/></angle>'
            '<amp><real value="1"/></amp></sine>',               # wrong output type
            '<sine id="s" type="real"><angle><real value="0"/></angle>'
            '<amp><real value="1"/></amp></sine>',               # wrong link type
            '<and id="a" type="bool"><link1><bool value="true"/></link1></and>',  # link missing
            '<not id="n" type="bool"><link><bool value="true"/></link>'
            '<link><bool value="false"/></link></not>',          # duplicate link
        ]
        for body in bad:
            with self.subTest(body=body[:24]):
                with self.assertRaises(SIFParseError):
                    parse_sif(doc(body))

    def test_parse_known_good_synfig_markup(self):
        sif = (
            '<canvas version="1.0" width="480" height="270" fps="24"><defs>'
            '<range id="r" type="real"><min><real value="0"/></min>'
            '<max><real value="1"/></max><link><real value="2"/></link></range>'
            '<compare id="c" type="bool"><lhs><real value="1"/></lhs>'
            '<rhs><real value="2"/></rhs><greater><bool value="false"/></greater>'
            '<equal><bool value="false"/></equal><less><bool value="true"/></less></compare>'
            "</defs></canvas>"
        )
        parsed = parse_sif(sif)
        out = ET.tostring(parsed.to_xml_element(ET)).decode()
        self.assertIn('<range id="r" type="real">', out)
        self.assertIn('<compare id="c" type="bool">', out)


if __name__ == "__main__":
    unittest.main()
