"""Module organization, compatibility and registration tests for layer categories."""

import unittest
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.blurs import BlurLayer, MotionBlurLayer, RadialBlurLayer
from synpyg.distortions import (
    CurveWarpLayer,
    InsideOutLayer,
    SpherizeLayer,
    TwirlLayer,
    WarpLayer,
)
from synpyg.filters import (
    ChromaKeyLayer,
    ClampLayer,
    ColorCorrectLayer,
    Halftone2Layer,
    Halftone3Layer,
    LumaKeyLayer,
)
from synpyg.shapes import (
    AdvancedOutlineLayer,
    CheckerBoardLayer,
    CircleLayer,
    FilledRectangleLayer,
    OutlineLayer,
    PolygonLayer,
    RectangleLayer,
    RegionLayer,
    StarLayer,
)
from synpyg.transforms import RotateLayer, StretchLayer, TranslateLayer, ZoomLayer
from synpyg.xmlio import parse_sif, registered_layers


class LayerCategoryModuleTests(unittest.TestCase):
    def test_category_classes_live_in_their_requested_modules(self):
        groups = (
            ("synpyg.shapes", (
                RegionLayer, OutlineLayer, AdvancedOutlineLayer, CircleLayer,
                RectangleLayer, FilledRectangleLayer, StarLayer, PolygonLayer, CheckerBoardLayer,
            )),
            ("synpyg.transforms", (TranslateLayer, RotateLayer, ZoomLayer, StretchLayer)),
            ("synpyg.blurs", (MotionBlurLayer, BlurLayer, RadialBlurLayer)),
            ("synpyg.filters", (
                ColorCorrectLayer, ChromaKeyLayer, LumaKeyLayer,
                Halftone2Layer, Halftone3Layer, ClampLayer,
            )),
            ("synpyg.distortions", (
                TwirlLayer, CurveWarpLayer, InsideOutLayer, SpherizeLayer, WarpLayer,
            )),
        )
        for module, classes in groups:
            for cls in classes:
                with self.subTest(cls=cls.__name__):
                    self.assertEqual(cls.__module__, module)

    def test_layer_module_keeps_backward_compatible_exports(self):
        from synpyg import layer as legacy

        categories = (
            CircleLayer, RectangleLayer, FilledRectangleLayer, StarLayer, PolygonLayer, RegionLayer,
            OutlineLayer, AdvancedOutlineLayer, CheckerBoardLayer,
            TranslateLayer, RotateLayer, ZoomLayer, StretchLayer,
            MotionBlurLayer, BlurLayer, RadialBlurLayer,
            ColorCorrectLayer, ChromaKeyLayer, LumaKeyLayer,
            Halftone2Layer, Halftone3Layer, ClampLayer,
            TwirlLayer, CurveWarpLayer, InsideOutLayer, SpherizeLayer, WarpLayer,
        )
        for cls in categories:
            with self.subTest(cls=cls.__name__):
                self.assertIs(getattr(legacy, cls.__name__), cls)

    def test_distortions_keeps_legacy_stretch_and_clamp_exports(self):
        from synpyg.distortions import ClampLayer as LegacyClampLayer
        from synpyg.distortions import StretchLayer as LegacyStretchLayer

        self.assertIs(LegacyStretchLayer, StretchLayer)
        self.assertIs(LegacyClampLayer, ClampLayer)

    def test_all_requested_layer_types_are_registered(self):
        registered = registered_layers()
        expected = {
            "region": RegionLayer,
            "outline": OutlineLayer,
            "advanced_outline": AdvancedOutlineLayer,
            "circle": CircleLayer,
            "rectangle": RectangleLayer,
            "filled_rectangle": FilledRectangleLayer,
            "star": StarLayer,
            "polygon": PolygonLayer,
            "checker_board": CheckerBoardLayer,
            "translate": TranslateLayer,
            "rotate": RotateLayer,
            "zoom": ZoomLayer,
            "stretch": StretchLayer,
            "motion_blur": MotionBlurLayer,
            "blur": BlurLayer,
            "radial_blur": RadialBlurLayer,
            "colorcorrect": ColorCorrectLayer,
            "chromakey": ChromaKeyLayer,
            "lumakey": LumaKeyLayer,
            "halftone2": Halftone2Layer,
            "halftone3": Halftone3Layer,
            "clamp": ClampLayer,
            "twirl": TwirlLayer,
            "curve_warp": CurveWarpLayer,
            "inside_out": InsideOutLayer,
            "spherize": SpherizeLayer,
            "warp": WarpLayer,
        }
        for layer_type, cls in expected.items():
            with self.subTest(layer_type=layer_type):
                self.assertIs(registered[layer_type], cls)

    def test_requested_layers_round_trip_through_sif(self):
        canvas = Canvas()
        layers = [
            RegionLayer(), OutlineLayer(), AdvancedOutlineLayer(), CircleLayer(),
            RectangleLayer(), FilledRectangleLayer(), StarLayer(), PolygonLayer(), CheckerBoardLayer(),
            TranslateLayer(), RotateLayer(), ZoomLayer(), StretchLayer(),
            MotionBlurLayer(), BlurLayer(), RadialBlurLayer(),
            ColorCorrectLayer(), ChromaKeyLayer(), LumaKeyLayer(),
            Halftone2Layer(), Halftone3Layer(), ClampLayer(),
        ]
        canvas.append_child(*layers)
        xml = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        parsed = parse_sif(xml)
        self.assertEqual(
            [type(layer) for layer in parsed],
            [type(layer) for layer in layers],
        )

    def test_halftone3_native_indexed_parameter_names_round_trip(self):
        layer = Halftone3Layer()
        layer.origin = (1, 2)
        layer.size = (3, 4)
        layer.type = Halftone3Layer.TYPE_DIAMOND
        layer.subtractive = True
        layer.color_0 = (1, 0, 0, 1)
        layer.tone_0_origin = (5, 6)
        layer.tone_0_angle = 15
        layer.color_1 = (0, 1, 0, 1)
        layer.tone_1_origin = (7, 8)
        layer.tone_1_angle = 30
        layer.color_2 = (0, 0, 1, 1)
        layer.tone_2_origin = (9, 10)
        layer.tone_2_angle = 45
        xml = ET.tostring(layer.to_xml_element(ET), encoding="unicode")
        for name in (
            "color[0]", "tone[0].origin", "tone[0].angle",
            "color[1]", "tone[1].origin", "tone[1].angle",
            "color[2]", "tone[2].origin", "tone[2].angle",
        ):
            with self.subTest(param=name):
                self.assertIn(f'name="{name}"', xml)
        parsed_canvas = parse_sif(
            '<canvas version="1.2" width="100" height="100" fps="24">'
            + xml + "</canvas>"
        )
        parsed = parsed_canvas.first_child()
        self.assertEqual(parsed.tone_1_angle.value.data, 30.0)
        self.assertTrue(parsed.subtractive.value.data)

    def test_checkerboard_native_type_and_version(self):
        layer = CheckerBoardLayer()
        layer.color = (1, 1, 1, 1)
        layer.origin = (0, 0)
        layer.size = (2, 2)
        element = layer.to_xml_element(ET)
        self.assertEqual(element.get("type"), "checker_board")
        self.assertEqual(element.get("version"), "0.2")

    def test_blur_native_types_and_versions(self):
        self.assertEqual(BlurLayer().layer_type, "blur")
        self.assertEqual(BlurLayer().version, "0.3")
        self.assertEqual(RadialBlurLayer().layer_type, "radial_blur")
        self.assertEqual(RadialBlurLayer().version, "0.1")
        self.assertEqual(MotionBlurLayer().version, "0.2")

    def test_category_factories_work_on_canvas(self):
        canvas = Canvas()
        made = [
            canvas.add_checker_board_layer(),
            canvas.add_color_correct_layer(),
            canvas.add_chroma_key_layer(),
            canvas.add_luma_key_layer(),
            canvas.add_halftone2_layer(),
            canvas.add_halftone3_layer(),
            canvas.add_blur_layer(),
            canvas.add_radial_blur_layer(),
            canvas.add_motion_blur_layer(),
        ]
        self.assertEqual(
            [type(layer) for layer in made],
            [
                CheckerBoardLayer, ColorCorrectLayer, ChromaKeyLayer, LumaKeyLayer,
                Halftone2Layer, Halftone3Layer, BlurLayer, RadialBlurLayer,
                MotionBlurLayer,
            ],
        )

    def test_checkerboard_factory_alias_and_before_insertion(self):
        canvas = Canvas()
        anchor = canvas.add_solid_color_layer("Anchor")
        checker = canvas.add_checkerboard_layer("Checker")
        canvas.insert_before(anchor, checker)
        self.assertIs(canvas.first_child(), checker)

    def test_category_factories_work_inside_groups(self):
        group = Canvas().add_group_layer()
        self.assertIsInstance(group.add_checker_board_layer(), CheckerBoardLayer)
        self.assertIsInstance(group.add_filled_rectangle_layer(), FilledRectangleLayer)
        self.assertIsInstance(group.add_color_correct_layer(), ColorCorrectLayer)
        self.assertIsInstance(group.add_chroma_key_layer(), ChromaKeyLayer)
        self.assertIsInstance(group.add_luma_key_layer(), LumaKeyLayer)
        self.assertIsInstance(group.add_halftone2_layer(), Halftone2Layer)
        self.assertIsInstance(group.add_halftone3_layer(), Halftone3Layer)
        self.assertIsInstance(group.add_blur_layer(), BlurLayer)
        self.assertIsInstance(group.add_radial_blur_layer(), RadialBlurLayer)
        self.assertIsInstance(group.add_motion_blur_layer(), MotionBlurLayer)


if __name__ == "__main__":
    unittest.main()
