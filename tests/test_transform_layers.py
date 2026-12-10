import math
import unittest
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.layer import (
    GroupLayer,
    RotateLayer,
    ScaleLayer,
    StretchLayer,
    TranslateLayer,
    ZoomLayer,
)
from synpyg.value import Angle, Real, Vector
from synpyg.xmlio import SIFParseError, parse_sif, registered_layers


class TransformLayerTests(unittest.TestCase):
    def test_native_layer_types_and_versions_are_registered(self):
        registry = registered_layers()
        expected = {
            "translate": TranslateLayer,
            "rotate": RotateLayer,
            "zoom": ZoomLayer,
            "stretch": StretchLayer,
        }
        for layer_type, layer_class in expected.items():
            with self.subTest(layer_type=layer_type):
                self.assertIs(registry[layer_type], layer_class)
                layer = layer_class()
                self.assertEqual(layer.layer_type, layer_type)
                self.assertEqual(layer.version, "0.1")
        self.assertIs(ScaleLayer, ZoomLayer)

    def test_translate_uses_native_origin_and_python_offset_alias(self):
        layer = TranslateLayer("Move", offset=(2.5, -1))
        self.assertIs(layer.offset, layer.origin)
        self.assertIsInstance(layer.origin.value, Vector)
        self.assertEqual(layer.origin.value.data, (2.5, -1.0))

        layer.offset = (3, 4)
        self.assertEqual(layer.origin.value.data, (3.0, 4.0))

        with self.assertRaisesRegex(TypeError, "either origin or offset"):
            TranslateLayer(origin=(0, 0), offset=(1, 1))

    def test_rotate_stores_degrees_as_native_angle_amount(self):
        layer = RotateLayer("Turn", origin=(1, 2), angle=90)
        self.assertIs(layer.angle, layer.amount)
        self.assertIsInstance(layer.amount.value, Angle)
        self.assertEqual(layer.amount.value.data, 90.0)
        self.assertEqual(layer.origin.value.data, (1.0, 2.0))

        layer.angle = -45
        self.assertEqual(layer.amount.value.data, -45.0)

        with self.assertRaisesRegex(TypeError, "either amount or angle"):
            RotateLayer(amount=90, angle=90)

    def test_zoom_scale_factor_is_encoded_as_natural_log_amount(self):
        layer = ZoomLayer("Double", center=(2, 3), factor=2)
        self.assertIsInstance(layer.amount.value, Real)
        self.assertAlmostEqual(layer.amount.value.data, math.log(2))
        self.assertAlmostEqual(layer.factor, 2)
        self.assertAlmostEqual(layer.scale, 2)
        self.assertEqual(layer.center.value.data, (2.0, 3.0))

        layer.scale = 0.5
        self.assertAlmostEqual(layer.amount.value.data, math.log(0.5))
        self.assertAlmostEqual(layer.factor, 0.5)

    def test_zoom_native_amount_and_default_identity_factor(self):
        layer = ZoomLayer(amount=math.log(3))
        self.assertAlmostEqual(layer.factor, 3)
        self.assertAlmostEqual(layer.scale, 3)

        untouched = ZoomLayer()
        self.assertEqual(untouched.factor, 1.0)
        self.assertEqual(untouched.scale, 1.0)
        self.assertFalse(untouched.amount.has_value)

    def test_zoom_factor_rejects_nonpositive_nonfinite_and_boolean_values(self):
        for bad in (0, -1, float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    ZoomLayer(factor=bad)
        with self.assertRaises(TypeError):
            ZoomLayer(factor=True)

    def test_zoom_accepts_legacy_origin_constructor_alias(self):
        layer = ZoomLayer(origin=(4, 5), scale=1.5)
        self.assertIs(layer.origin, layer.center)
        self.assertEqual(layer.center.value.data, (4.0, 5.0))
        with self.assertRaisesRegex(TypeError, "either center or origin"):
            ZoomLayer(center=(0, 0), origin=(1, 1))
        with self.assertRaisesRegex(TypeError, "either factor or scale"):
            ZoomLayer(factor=2, scale=2)
        with self.assertRaisesRegex(TypeError, "either native amount or linear factor"):
            ZoomLayer(amount=0, factor=2)

    def test_stretch_uses_vector_amount_and_center(self):
        layer = StretchLayer("Wide", stretch=(2, 0.5), center=(1, -2))
        self.assertIs(layer.stretch, layer.amount)
        self.assertIsInstance(layer.amount.value, Vector)
        self.assertEqual(layer.amount.value.data, (2.0, 0.5))
        self.assertEqual(layer.center.value.data, (1.0, -2.0))

        layer.stretch = (1, 3)
        self.assertEqual(layer.amount.value.data, (1.0, 3.0))
        with self.assertRaisesRegex(TypeError, "either amount or stretch"):
            StretchLayer(amount=(1, 1), stretch=(2, 2))

    def test_serialization_uses_exact_synfig_parameter_names_and_value_types(self):
        translate = TranslateLayer("Move", offset=(1, 2))
        rotate = RotateLayer("Turn", origin=(3, 4), angle=30)
        zoom = ZoomLayer("Scale", center=(5, 6), factor=2)
        stretch = StretchLayer("Stretch", amount=(0.5, 2), center=(7, 8))

        self.assertEqual(translate.to_xml_element(ET).get("type"), "translate")
        self.assertEqual(rotate.to_xml_element(ET).get("type"), "rotate")
        self.assertEqual(zoom.to_xml_element(ET).get("type"), "zoom")
        self.assertEqual(stretch.to_xml_element(ET).get("type"), "stretch")

        def params(layer):
            return {p.get("name"): p[0] for p in layer.to_xml_element(ET).findall("param")}

        translate_params = params(translate)
        self.assertEqual(set(translate_params), {"origin"})
        self.assertEqual(translate_params["origin"].tag, "vector")

        rotate_params = params(rotate)
        self.assertEqual(set(rotate_params), {"origin", "amount"})
        self.assertEqual(rotate_params["origin"].tag, "vector")
        self.assertEqual(rotate_params["amount"].tag, "angle")
        self.assertEqual(rotate_params["amount"].get("value"), "30")

        zoom_params = params(zoom)
        self.assertEqual(set(zoom_params), {"center", "amount"})
        self.assertEqual(zoom_params["center"].tag, "vector")
        self.assertEqual(zoom_params["amount"].tag, "real")
        self.assertAlmostEqual(float(zoom_params["amount"].get("value")), math.log(2))

        stretch_params = params(stretch)
        self.assertEqual(set(stretch_params), {"amount", "center"})
        self.assertEqual(stretch_params["amount"].tag, "vector")
        self.assertEqual(stretch_params["center"].tag, "vector")

    def test_parser_reads_and_round_trips_all_four_native_transform_layers(self):
        source = """<canvas version="1.2" width="100" height="100" fps="24">
          <layer type="translate" active="true" version="0.1" desc="Move">
            <param name="origin"><vector><x>1.5</x><y>-2</y></vector></param>
          </layer>
          <layer type="rotate" active="true" version="0.1" desc="Turn">
            <param name="origin"><vector><x>0</x><y>1</y></vector></param>
            <param name="amount"><angle value="45"/></param>
          </layer>
          <layer type="zoom" active="true" version="0.1" desc="Zoom">
            <param name="center"><vector><x>2</x><y>3</y></vector></param>
            <param name="amount"><real value="0.6931471805599453"/></param>
          </layer>
          <layer type="stretch" active="true" version="0.1" desc="Stretch">
            <param name="amount"><vector><x>1.5</x><y>0.75</y></vector></param>
            <param name="center"><vector><x>-1</x><y>2</y></vector></param>
          </layer>
        </canvas>"""
        canvas = parse_sif(source)
        translate, rotate, zoom, stretch = list(canvas)

        self.assertIsInstance(translate, TranslateLayer)
        self.assertEqual(translate.offset.value.data, (1.5, -2.0))
        self.assertIsInstance(rotate, RotateLayer)
        self.assertEqual(rotate.angle.value.data, 45.0)
        self.assertIsInstance(zoom, ZoomLayer)
        self.assertAlmostEqual(zoom.factor, 2.0)
        self.assertIsInstance(stretch, StretchLayer)
        self.assertEqual(stretch.amount.value.data, (1.5, 0.75))

        saved = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        reparsed = parse_sif(saved)
        t2, r2, z2, s2 = list(reparsed)
        self.assertEqual(t2.origin.value.data, (1.5, -2.0))
        self.assertEqual(r2.amount.value.data, 45.0)
        self.assertAlmostEqual(z2.amount.value.data, math.log(2))
        self.assertEqual(s2.center.value.data, (-1.0, 2.0))

    def test_zoom_parser_accepts_legacy_origin_but_writes_center(self):
        source = """<canvas version="1.2" width="10" height="10" fps="24">
          <layer type="zoom" active="true" version="0.1">
            <param name="origin"><vector><x>4</x><y>5</y></vector></param>
            <param name="amount"><real value="0.0"/></param>
          </layer>
        </canvas>"""
        layer = parse_sif(source).first_child()
        self.assertEqual(layer.center.value.data, (4.0, 5.0))
        saved = layer.to_xml_element(ET)
        self.assertIsNotNone(saved.find("param[@name='center']/vector"))
        self.assertIsNone(saved.find("param[@name='origin']"))

    def test_zoom_legacy_origin_and_current_center_duplicate_is_rejected(self):
        source = """<canvas version="1.2" width="10" height="10" fps="24">
          <layer type="zoom" active="true" version="0.1">
            <param name="origin"><vector><x>0</x><y>0</y></vector></param>
            <param name="center"><vector><x>1</x><y>1</y></vector></param>
          </layer>
        </canvas>"""
        with self.assertRaisesRegex(SIFParseError, "duplicate parameter 'center'"):
            parse_sif(source)

    def test_grouping_helpers_insert_transform_layers_in_order(self):
        canvas = Canvas()
        base = canvas.add_circle_layer("Base")
        translate = canvas.add_translate_layer("Move", offset=(1, 0))
        rotate = canvas.add_rotate_layer("Turn", angle=15)
        zoom = canvas.add_scale_layer("Scale", factor=1.25)
        stretch = canvas.add_stretch_layer("Stretch", amount=(1, 2))
        last = canvas.add_circle_layer("Last")
        inserted = canvas.add_zoom_layer("Zoom before last", before=last, factor=2)

        self.assertEqual(
            list(canvas),
            [base, translate, rotate, zoom, stretch, inserted, last],
        )
        self.assertIsInstance(zoom, ScaleLayer)
        self.assertIsInstance(inserted, ZoomLayer)
        self.assertEqual(zoom.factor, 1.25)
        self.assertEqual(inserted.factor, 2.0)

    def test_transform_helpers_are_available_on_group_layers(self):
        canvas = Canvas()
        group = canvas.add_group_layer("Transformed artwork")
        translate = group.add_translate_layer(offset=(1, 2))
        rotate = group.add_rotate_layer(angle=90)
        zoom = group.add_zoom_layer(factor=2)
        stretch = group.add_stretch_layer(amount=(1, 0.5))
        self.assertEqual(list(group), [translate, rotate, zoom, stretch])
        self.assertIsInstance(group, GroupLayer)

        saved = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        reparsed = parse_sif(saved)
        parsed_group = reparsed.first_child()
        self.assertIsInstance(parsed_group, GroupLayer)
        self.assertEqual(
            [layer.layer_type for layer in parsed_group],
            ["translate", "rotate", "zoom", "stretch"],
        )


if __name__ == "__main__":
    unittest.main()
