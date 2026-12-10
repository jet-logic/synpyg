import unittest
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.distortions import (
    ClampLayer,
    CurveWarpLayer,
    InsideOutLayer,
    PerspectiveLayer,
    SpherizeLayer,
    StretchLayer,
    TwirlLayer,
    WarpLayer,
)
from synpyg.filters import ClampLayer as FilterClampLayer
from synpyg.transforms import StretchLayer as TransformStretchLayer
from synpyg.gradients import (
    ConicalGradientLayer,
    CurveGradientLayer,
    LinearGradientLayer,
    NoiseGradientLayer,
    NoiseLayer,
    RadialGradientLayer,
    SpiralGradientLayer,
)
from synpyg.layer import (
    ClampLayer as LegacyClampLayer,
    CurveGradientLayer as LegacyCurveGradientLayer,
    LinearGradientLayer as LegacyLinearGradientLayer,
    NoiseLayer as LegacyNoiseLayer,
    StretchLayer as LegacyStretchLayer,
    TwirlLayer as LegacyTwirlLayer,
)
from synpyg.value import Gradient, Spline
from synpyg.xmlio import parse_sif, registered_layers


def sample_gradient():
    return [(0, (1, 0, 0, 1)), (1, (0, 0, 1, 1))]


class GradientModuleTests(unittest.TestCase):
    def test_existing_gradient_classes_are_moved_and_legacy_imports_work(self):
        for cls in (
            LinearGradientLayer,
            RadialGradientLayer,
            ConicalGradientLayer,
            SpiralGradientLayer,
        ):
            self.assertEqual(cls.__module__, "synpyg.gradients")
        self.assertIs(LegacyLinearGradientLayer, LinearGradientLayer)

    def test_curve_gradient_uses_native_sif_parameter_names(self):
        curve = Spline(
            [((0, 0), (1, 0)), ((2, 1), (1, 0))],
            loop=False,
        )
        layer = CurveGradientLayer(
            "Curve gradient",
            offset=(1, 2),
            width=3.5,
            vertices=curve,
            gradient=sample_gradient(),
            loop=True,
            zigzag=False,
            perpendicular=True,
            fast=False,
        )
        element = layer.to_xml_element(ET)
        self.assertEqual(element.get("type"), "curve_gradient")
        names = {child.get("name") for child in element.findall("param")}
        self.assertEqual(
            names,
            {
                "origin", "width", "bline", "gradient", "loop",
                "zigzag", "perpendicular", "fast",
            },
        )
        self.assertIsInstance(layer.gradient.value, Gradient)
        self.assertEqual(layer.offset.value.data, (1.0, 2.0))
        self.assertEqual(layer.vertices.value.data[0][0].vertex.data, (0.0, 0.0))

    def test_curve_gradient_round_trips_through_sif_parser(self):
        canvas = Canvas()
        curve = Spline([((0, 0), (1, 0)), ((2, 1), (0, 1))])
        canvas.add_curve_gradient_layer(
            "Curve",
            origin=(2, 3),
            width=4,
            bline=curve,
            gradient=sample_gradient(),
            perpendicular=True,
        )
        xml = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        parsed = parse_sif(xml)
        layer = parsed.first_child()
        self.assertIsInstance(layer, CurveGradientLayer)
        self.assertEqual(layer.origin.value.data, (2.0, 3.0))
        self.assertEqual(layer.bline.value.points[0].vertex.data, (0.0, 0.0))
        self.assertTrue(layer.perpendicular.value.data)

    def test_curve_gradient_parser_accepts_ui_aliases(self):
        xml = '''<canvas version="1.2" width="480" height="270" fps="24">
          <layer type="curve_gradient" version="0.1" active="true">
            <param name="offset"><vector><x>1</x><y>2</y></vector></param>
            <param name="vertices"><bline /></param>
          </layer>
        </canvas>'''
        parsed = parse_sif(xml)
        layer = parsed.first_child()
        self.assertEqual(layer.origin.value.data, (1.0, 2.0))
        self.assertIsInstance(layer.bline.value, Spline)

    def test_noise_layer_matches_native_noise_gradient_schema(self):
        layer = NoiseGradientLayer(
            "Noise",
            gradient=sample_gradient(),
            random_seed=1234,
            size=(10, 20),
            interpolation=2,
            detail=5,
            animation_speed=0.25,
            turbulent=True,
            do_alpha=True,
            super_sampling=False,
        )
        element = layer.to_xml_element(ET)
        self.assertEqual(element.get("type"), "noise")
        self.assertEqual(element.get("version"), "0.0")
        params = {p.get("name"): p for p in element.findall("param")}
        self.assertEqual(params["seed"].find("integer").get("value"), "1234")
        self.assertEqual(params["size"].find("vector/x").text, "10")
        self.assertEqual(params["smooth"].find("integer").get("value"), "2")
        self.assertEqual(params["detail"].find("integer").get("value"), "5")
        self.assertEqual(params["speed"].find("real").get("value"), "0.25")
        self.assertEqual(params["turbulent"].find("bool").get("value"), "true")
        self.assertEqual(params["do_alpha"].find("bool").get("value"), "true")
        self.assertEqual(params["super_sample"].find("bool").get("value"), "false")
        self.assertIs(layer.seed, layer.random_seed)
        self.assertIs(layer.smooth, layer.interpolation)
        self.assertIs(layer.speed, layer.animation_speed)
        self.assertIs(layer.super_sample, layer.super_sampling)

    def test_noise_gradient_round_trips_and_noise_aliases(self):
        canvas = Canvas()
        added = canvas.add_noise_layer(
            "Noise", seed=9, size=(2, 3), smooth=1, detail=4, speed=0.5
        )
        self.assertIsInstance(added, NoiseGradientLayer)
        self.assertIs(NoiseLayer, NoiseGradientLayer)
        self.assertIsInstance(canvas.add_noise_gradient_layer(), NoiseGradientLayer)
        xml = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        parsed = parse_sif(xml)
        first = list(parsed)[0]
        self.assertIsInstance(first, NoiseGradientLayer)
        self.assertEqual(first.seed.value.data, 9)
        self.assertEqual(first.size.value.data, (2.0, 3.0))

    def test_noise_rejects_duplicate_native_and_alias_arguments(self):
        with self.assertRaisesRegex(TypeError, "either native seed name or its alias"):
            NoiseGradientLayer(seed=3, random_seed=3)
        with self.assertRaisesRegex(TypeError, "either native interpolation name or its alias"):
            NoiseGradientLayer(smooth=1, interpolation=1)

    def test_noise_parser_accepts_documentation_aliases(self):
        xml = """<canvas version=\"1.2\" width=\"480\" height=\"270\" fps=\"24\">
          <layer type=\"noise\" version=\"0.0\" active=\"true\">
            <param name=\"random_seed\"><integer value=\"42\" /></param>
            <param name=\"interpolation\"><integer value=\"2\" /></param>
            <param name=\"animation_speed\"><real value=\"0.5\" /></param>
            <param name=\"super_sampling\"><bool value=\"true\" /></param>
          </layer>
        </canvas>"""
        layer = parse_sif(xml).first_child()
        self.assertEqual(layer.seed.value.data, 42)
        self.assertEqual(layer.smooth.value.data, 2)
        self.assertEqual(layer.speed.value.data, 0.5)
        self.assertTrue(layer.super_sample.value.data)

    def test_gradient_helpers_work_inside_groups(self):
        group = Canvas().add_group_layer()
        self.assertIsInstance(group.add_curve_gradient_layer(), CurveGradientLayer)
        self.assertIsInstance(group.add_noise_layer(), NoiseGradientLayer)
        self.assertIsInstance(
            group.add_noise_gradient_layer(), NoiseGradientLayer
        )

    def test_gradient_types_are_registered(self):
        registered = registered_layers()
        self.assertIs(registered["curve_gradient"], CurveGradientLayer)
        self.assertIs(registered["noise"], NoiseGradientLayer)


class DistortionModuleTests(unittest.TestCase):
    def test_distortion_classes_live_in_distortions_module(self):
        for cls in (
            TwirlLayer, InsideOutLayer, CurveWarpLayer, SpherizeLayer, WarpLayer,
        ):
            self.assertEqual(cls.__module__, "synpyg.distortions")
        self.assertEqual(TransformStretchLayer.__module__, "synpyg.transforms")
        self.assertEqual(FilterClampLayer.__module__, "synpyg.filters")
        self.assertIs(StretchLayer, TransformStretchLayer)
        self.assertIs(ClampLayer, FilterClampLayer)
        self.assertIs(PerspectiveLayer, WarpLayer)
        self.assertIs(LegacyStretchLayer, StretchLayer)
        self.assertIs(LegacyTwirlLayer, TwirlLayer)
        self.assertIs(LegacyClampLayer, ClampLayer)

    def test_distortion_factories_use_new_module_classes(self):
        canvas = Canvas()
        made = [
            canvas.add_stretch_layer(),
            canvas.add_twirl_layer(),
            canvas.add_inside_out_layer(),
            canvas.add_curve_warp_layer(),
            canvas.add_spherize_layer(),
            canvas.add_warp_layer(),
            canvas.add_clamp_layer(),
        ]
        self.assertEqual(
            [type(layer) for layer in made],
            [StretchLayer, TwirlLayer, InsideOutLayer, CurveWarpLayer,
             SpherizeLayer, WarpLayer, ClampLayer],
        )

    def test_distortion_factories_work_inside_groups(self):
        canvas = Canvas()
        group = canvas.add_group_layer()
        self.assertIsInstance(group.add_twirl_layer(), TwirlLayer)
        self.assertIsInstance(group.add_stretch_layer(), StretchLayer)
        self.assertIsInstance(group.add_curve_warp_layer(), CurveWarpLayer)
        self.assertIsInstance(group.add_clamp_layer(), ClampLayer)

    def test_parser_registry_keeps_distortion_types(self):
        registered = registered_layers()
        for key, cls in (
            ("stretch", StretchLayer),
            ("twirl", TwirlLayer),
            ("inside_out", InsideOutLayer),
            ("curve_warp", CurveWarpLayer),
            ("spherize", SpherizeLayer),
            ("warp", WarpLayer),
            ("clamp", ClampLayer),
        ):
            self.assertIs(registered[key], cls)

    def test_old_layer_import_star_re_exports_moved_classes(self):
        namespace = {}
        exec("from synpyg.layer import *", namespace)
        self.assertIs(namespace["LinearGradientLayer"], LinearGradientLayer)
        self.assertIs(namespace["CurveGradientLayer"], CurveGradientLayer)
        self.assertIs(namespace["TwirlLayer"], TwirlLayer)
        self.assertIs(namespace["ClampLayer"], ClampLayer)


if __name__ == "__main__":
    unittest.main()
