import unittest
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.layer import (
    ClampLayer,
    CurveWarpLayer,
    InsideOutLayer,
    PerspectiveLayer,
    SpherizeLayer,
    TwirlLayer,
    WarpLayer,
)
from synpyg.value import Angle, Boolean, Integer, Real, Spline, Vector
from synpyg.xmlio import parse_sif, registered_layers


class DistortionLayerTests(unittest.TestCase):
    def test_native_types_and_versions_are_registered(self):
        registry = registered_layers()
        expected = {
            "twirl": (TwirlLayer, "0.1"),
            "inside_out": (InsideOutLayer, "0.1"),
            "curve_warp": (CurveWarpLayer, "0.1"),
            "spherize": (SpherizeLayer, "0.2"),
            "warp": (WarpLayer, "0.1"),
            "clamp": (ClampLayer, "0.2"),
        }
        for layer_type, (layer_class, version) in expected.items():
            with self.subTest(layer_type=layer_type):
                self.assertIs(registry[layer_type], layer_class)
                layer = layer_class()
                self.assertEqual(layer.layer_type, layer_type)
                self.assertEqual(layer.version, version)
        self.assertIs(PerspectiveLayer, WarpLayer)

    def test_twirl_uses_native_angle_and_boolean_parameters(self):
        layer = TwirlLayer(
            "Vortex",
            center=(1, 2),
            radius=3,
            angle=90,
            distort_inside=False,
            distort_outside=True,
        )
        self.assertIsInstance(layer.center.value, Vector)
        self.assertEqual(layer.center.value.data, (1.0, 2.0))
        self.assertIsInstance(layer.radius.value, Real)
        self.assertEqual(layer.radius.value.data, 3.0)
        self.assertIsInstance(layer.rotations.value, Angle)
        self.assertEqual(layer.rotations.value.data, 90.0)
        self.assertIs(layer.angle, layer.rotations)
        self.assertEqual(layer.distort_inside.value.data, False)
        self.assertEqual(layer.distort_outside.value.data, True)
        layer.angle = -45
        self.assertEqual(layer.rotations.value.data, -45.0)
        with self.assertRaisesRegex(TypeError, "either rotations or angle"):
            TwirlLayer(rotations=0, angle=0)

    def test_inside_out_uses_native_origin_parameter(self):
        layer = InsideOutLayer("Invert space", origin=(2, -3))
        self.assertEqual(layer.origin.value.data, (2.0, -3.0))
        xml = layer.to_xml_element(ET)
        self.assertEqual(xml.get("type"), "inside_out")
        self.assertEqual([p.get("name") for p in xml.findall("param")], ["origin"])

    def test_curve_warp_maps_python_aliases_to_native_bline_parameters(self):
        layer = CurveWarpLayer(
            "Bend",
            origin=(0, 1),
            width=2.5,
            start_point=(-2, 0),
            end_point=(2, 0),
            vertices=[(-2, 0), (0, 1), (2, 0)],
            fast=False,
        )
        self.assertIs(layer.width, layer.perp_width)
        self.assertIs(layer.vertices, layer.bline)
        self.assertEqual(layer.perp_width.value.data, 2.5)
        self.assertIsInstance(layer.bline.value, Spline)
        self.assertEqual(len(layer.bline.value.points), 3)
        self.assertFalse(layer.fast.value.data)
        xml = layer.to_xml_element(ET)
        params = {p.get("name"): p[0] for p in xml.findall("param")}
        self.assertEqual(
            set(params),
            {"origin", "perp_width", "start_point", "end_point", "bline", "fast"},
        )
        self.assertEqual(params["bline"].tag, "bline")
        with self.assertRaisesRegex(TypeError, "either perp_width or width"):
            CurveWarpLayer(perp_width=1, width=1)
        with self.assertRaisesRegex(TypeError, "either bline or vertices"):
            CurveWarpLayer(bline=[], vertices=[])

    def test_spherize_uses_native_integer_distortion_type(self):
        layer = SpherizeLayer(
            "Horizontal bar",
            position=(0.5, -1),
            radius=2,
            amount=-0.75,
            distort_type=SpherizeLayer.TYPE_VERTICAL_BAR,
            clip=True,
        )
        self.assertEqual(layer.center.value.data, (0.5, -1.0))
        self.assertIs(layer.position, layer.center)
        self.assertEqual(layer.radius.value.data, 2.0)
        self.assertEqual(layer.amount.value.data, -0.75)
        self.assertIsInstance(layer.type.value, Integer)
        self.assertEqual(layer.type.value.data, SpherizeLayer.TYPE_VERTICAL_BAR)
        self.assertEqual(SpherizeLayer.TYPE_NORMAL, 0)
        self.assertEqual(SpherizeLayer.TYPE_DISTH, 1)
        self.assertEqual(SpherizeLayer.TYPE_DISTV, 2)
        self.assertIs(layer.distort_type, layer.type)
        self.assertIsInstance(layer.clip.value, Boolean)
        self.assertTrue(layer.clip.value.data)
        layer.percent = 0.25
        self.assertEqual(layer.amount.value.data, 0.25)

    def test_perspective_is_the_native_warp_layer(self):
        layer = PerspectiveLayer(
            "Perspective",
            source_top_left=(-1, 1),
            source_bottom_right=(1, -1),
            destination_tl=(-2, 2),
            destination_tr=(2, 2),
            destination_br=(1, -2),
            destination_bl=(-1, -2),
            clip=True,
            horizon=5,
        )
        self.assertIs(layer.source_tl, layer.src_tl)
        self.assertEqual(layer.src_tl.value.data, (-1.0, 1.0))
        self.assertEqual(layer.src_br.value.data, (1.0, -1.0))
        self.assertEqual(layer.dest_tl.value.data, (-2.0, 2.0))
        self.assertEqual(layer.dest_tr.value.data, (2.0, 2.0))
        self.assertEqual(layer.dest_br.value.data, (1.0, -2.0))
        self.assertEqual(layer.dest_bl.value.data, (-1.0, -2.0))
        self.assertTrue(layer.clip.value.data)
        self.assertEqual(layer.horizon.value.data, 5.0)
        xml = layer.to_xml_element(ET)
        self.assertEqual(xml.get("type"), "warp")
        self.assertEqual(
            {p.get("name") for p in xml.findall("param")},
            {"src_tl", "src_br", "dest_tl", "dest_tr", "dest_br", "dest_bl", "clip", "horizon"},
        )

    def test_clamp_layer_parameters_and_filter_category_version(self):
        layer = ClampLayer(
            "Clamp colors",
            invert_negative=True,
            clamp_ceiling=False,
            ceiling=0.9,
            floor=0.1,
        )
        self.assertEqual(layer.layer_type, "clamp")
        self.assertEqual(layer.version, "0.2")
        self.assertTrue(layer.invert_negative.value.data)
        self.assertFalse(layer.clamp_ceiling.value.data)
        self.assertEqual(layer.ceiling.value.data, 0.9)
        self.assertEqual(layer.floor.value.data, 0.1)
        xml = layer.to_xml_element(ET)
        self.assertEqual(
            {p.get("name") for p in xml.findall("param")},
            {"invert_negative", "clamp_ceiling", "ceiling", "floor"},
        )

    def test_parser_reads_and_round_trips_all_requested_layers(self):
        canvas = Canvas()
        canvas.add_twirl_layer(
            "twirl", center=(1, 2), radius=3, rotations=30,
            distort_inside=True, distort_outside=False,
        )
        canvas.add_inside_out_layer("inside_out", origin=(2, 3))
        canvas.add_curve_warp_layer(
            "curve", origin=(0, 1), width=2, start_point=(-1, 0),
            end_point=(1, 0), vertices=[(-1, 0), (0, 1), (1, 0)], fast=True,
        )
        canvas.add_spherize_layer(
            "sphere", center=(0, 0), radius=2, amount=0.5, type=2, clip=True,
        )
        canvas.add_perspective_layer(
            "perspective", src_tl=(-1, 1), src_br=(1, -1),
            dest_tl=(-1, 1), dest_tr=(1, 1), dest_br=(1, -1), dest_bl=(-1, -1),
        )
        canvas.add_clamp_layer(
            "clamp", invert_negative=False, clamp_ceiling=True, ceiling=1, floor=0,
        )

        serialized = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        parsed = parse_sif(serialized)
        self.assertEqual(
            [layer.layer_type for layer in parsed],
            ["twirl", "inside_out", "curve_warp", "spherize", "warp", "clamp"],
        )
        twirl, inside, curve, sphere, perspective, clamp = list(parsed)
        self.assertIsInstance(twirl, TwirlLayer)
        self.assertEqual(twirl.rotations.value.data, 30.0)
        self.assertIsInstance(inside, InsideOutLayer)
        self.assertIsInstance(curve.bline.value, Spline)
        self.assertEqual(curve.width.value.data, 2.0)
        self.assertIsInstance(sphere, SpherizeLayer)
        self.assertEqual(sphere.type.value.data, 2)
        self.assertIsInstance(perspective, WarpLayer)
        self.assertIsInstance(clamp, ClampLayer)
        self.assertEqual(clamp.floor.value.data, 0.0)

    def test_parser_accepts_curve_warp_ui_aliases_and_spherize_percent(self):
        source = """<canvas version="1.2" width="100" height="100" fps="24">
          <layer type="curve_warp" version="0.1" active="true">
            <param name="width"><real value="3"/></param>
            <param name="vertices"><bline type="bline_point"><entry>
              <composite type="bline_point"><point><vector><x>0</x><y>0</y></vector></point>
                <t1 type="vector"><radius><real value="1"/></radius><theta><angle value="0"/></theta></t1>
                <width><real value="1"/></width><origin><real value="0.5"/></origin><split><bool value="false"/></split>
              </composite>
            </entry></bline></param>
          </layer>
          <layer type="spherize" version="0.2" active="true">
            <param name="percent"><real value="0.25"/></param>
          </layer>
        </canvas>"""
        parsed = parse_sif(source)
        curve, sphere = list(parsed)
        self.assertEqual(curve.perp_width.value.data, 3.0)
        self.assertIsInstance(curve.bline.value, Spline)
        self.assertEqual(sphere.amount.value.data, 0.25)
        saved = ET.tostring(parsed.to_xml_element(ET), encoding="unicode")
        self.assertIn('name="perp_width"', saved)
        self.assertIn('name="bline"', saved)
        self.assertIn('name="amount"', saved)

    def test_canvas_and_group_factories_support_before_insertion(self):
        canvas = Canvas()
        first = canvas.add_twirl_layer("first")
        middle = canvas.add_perspective_layer("perspective", before=first)
        last = canvas.add_clamp_layer("last")
        self.assertEqual(list(canvas), [middle, first, last])
        self.assertEqual(middle.layer_type, "warp")

        group = canvas.add_group_layer("group")
        expected = [
            group.add_twirl_layer("twirl"),
            group.add_inside_out_layer("inside"),
            group.add_curve_warp_layer("curve"),
            group.add_spherize_layer("sphere"),
            group.add_warp_layer("warp"),
            group.add_clamp_layer("clamp"),
        ]
        self.assertEqual(list(group), expected)
        self.assertEqual(
            [layer.layer_type for layer in group],
            ["twirl", "inside_out", "curve_warp", "spherize", "warp", "clamp"],
        )

    def test_invalid_alias_combinations_are_rejected(self):
        with self.assertRaisesRegex(TypeError, "either center or position"):
            SpherizeLayer(center=(0, 0), position=(1, 1))
        with self.assertRaisesRegex(TypeError, "either amount or percent"):
            SpherizeLayer(amount=1, percent=1)
        with self.assertRaisesRegex(TypeError, "either type or distort_type"):
            SpherizeLayer(type=0, distort_type=0)
        with self.assertRaisesRegex(TypeError, "only one spelling"):
            WarpLayer(src_tl=(0, 0), source_top_left=(0, 0))


if __name__ == "__main__":
    unittest.main()
