"""Tests for Synfig Noise Distort and XOR Pattern layers."""

import unittest
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.distortions import NoiseDistortLayer
from synpyg.layer import XORPatternLayer, XorPatternLayer
from synpyg.value import Boolean, Integer, Real, Vector
from synpyg.xmlio import parse_sif, registered_layers


class NoiseDistortLayerTests(unittest.TestCase):
    def test_native_layer_type_version_and_parameter_types(self):
        layer = NoiseDistortLayer(
            "Noise displacement",
            displacement=(0.1, 0.2),
            size=(2, 3),
            seed=1234,
            smooth=1,
            detail=5,
            speed=0.25,
            turbulent=True,
        )

        self.assertEqual(layer.layer_type, "noise_distort")
        self.assertEqual(layer.version, "0.1")
        self.assertIsInstance(layer.displacement.value, Vector)
        self.assertEqual(layer.displacement.value.data, (0.1, 0.2))
        self.assertIsInstance(layer.size.value, Vector)
        self.assertEqual(layer.size.value.data, (2.0, 3.0))
        self.assertIsInstance(layer.seed.value, Integer)
        self.assertEqual(layer.seed.value.data, 1234)
        self.assertIsInstance(layer.smooth.value, Integer)
        self.assertEqual(layer.smooth.value.data, 1)
        self.assertIsInstance(layer.detail.value, Integer)
        self.assertEqual(layer.detail.value.data, 5)
        self.assertIsInstance(layer.speed.value, Real)
        self.assertEqual(layer.speed.value.data, 0.25)
        self.assertIsInstance(layer.turbulent.value, Boolean)
        self.assertTrue(layer.turbulent.value.data)

    def test_ui_aliases_map_to_native_parameters(self):
        layer = NoiseDistortLayer(
            random_seed=9,
            interpolation=2,
            animation_speed=0.5,
        )

        self.assertIs(layer.random_seed, layer.seed)
        self.assertEqual(layer.seed.value.data, 9)
        self.assertIs(layer.interpolation, layer.smooth)
        self.assertEqual(layer.smooth.value.data, 2)
        self.assertIs(layer.animation_speed, layer.speed)
        self.assertEqual(layer.speed.value.data, 0.5)

        layer.random_seed = 10
        layer.interpolation = 3
        layer.animation_speed = 1.25
        self.assertEqual(layer.seed.value.data, 10)
        self.assertEqual(layer.smooth.value.data, 3)
        self.assertEqual(layer.speed.value.data, 1.25)

    def test_native_names_are_written_to_xml(self):
        layer = NoiseDistortLayer(
            displacement=(0.25, 0.5),
            size=(1, 2),
            random_seed=7,
            interpolation=1,
            detail=4,
            animation_speed=0.75,
            turbulent=False,
        )
        element = layer.to_xml_element(ET)
        self.assertEqual(element.get("type"), "noise_distort")
        self.assertEqual(
            {param.get("name") for param in element.findall("param")},
            {"displacement", "size", "seed", "smooth", "detail", "speed", "turbulent"},
        )

    def test_native_and_alias_names_round_trip(self):
        xml = """<canvas version="1.2" width="100" height="100" fps="24">
          <layer type="noise_distort" version="0.1" active="true" desc="Noise">
            <param name="displacement"><vector><x>0.25</x><y>0.5</y></vector></param>
            <param name="size"><vector><x>2</x><y>3</y></vector></param>
            <param name="seed"><integer value="101"/></param>
            <param name="smooth"><integer value="1"/></param>
            <param name="detail"><integer value="6"/></param>
            <param name="speed"><real value="0.5"/></param>
            <param name="turbulent"><bool value="true"/></param>
          </layer>
        </canvas>"""
        canvas = parse_sif(xml)
        layer = next(iter(canvas))
        self.assertIsInstance(layer, NoiseDistortLayer)
        self.assertEqual(layer.seed.value.data, 101)
        self.assertEqual(layer.displacement.value.data, (0.25, 0.5))
        output = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        self.assertIn('name="seed"', output)
        self.assertIn('type="noise_distort"', output)

        alias_xml = xml.replace('name="seed"', 'name="random_seed"')
        alias_canvas = parse_sif(alias_xml)
        alias_layer = next(iter(alias_canvas))
        self.assertEqual(alias_layer.seed.value.data, 101)

    def test_conflicting_native_and_alias_arguments_are_rejected(self):
        for kwargs, expected in (
            ({"seed": 1, "random_seed": 2}, "seed"),
            ({"smooth": 1, "interpolation": 2}, "interpolation"),
            ({"speed": 1, "animation_speed": 2}, "animation speed"),
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaisesRegex(TypeError, expected):
                    NoiseDistortLayer(**kwargs)


class XorPatternLayerTests(unittest.TestCase):
    def test_native_type_and_parameter_values(self):
        layer = XorPatternLayer(
            "XOR",
            origin=(0.125, 0.25),
            size=(0.25, 0.5),
        )
        self.assertEqual(layer.layer_type, "xor_pattern")
        self.assertEqual(layer.version, "0.1")
        self.assertIsInstance(layer.origin.value, Vector)
        self.assertEqual(layer.origin.value.data, (0.125, 0.25))
        self.assertIsInstance(layer.size.value, Vector)
        self.assertEqual(layer.size.value.data, (0.25, 0.5))
        self.assertIs(layer.offset, layer.origin)

    def test_offset_is_a_python_and_xml_alias_for_origin(self):
        layer = XorPatternLayer(offset=(1, 2), size=(3, 4))
        self.assertEqual(layer.origin.value.data, (1.0, 2.0))
        self.assertEqual(layer.offset.value.data, (1.0, 2.0))
        element = layer.to_xml_element(ET)
        self.assertEqual(element.get("type"), "xor_pattern")
        self.assertEqual(
            [param.get("name") for param in element.findall("param")],
            ["origin", "size"],
        )

        legacy_xml = """<canvas version="1.2" width="100" height="100" fps="24">
          <layer type="xor_pattern" version="0.1" active="true">
            <param name="offset"><vector><x>1</x><y>2</y></vector></param>
            <param name="size"><vector><x>3</x><y>4</y></vector></param>
          </layer>
        </canvas>"""
        parsed = parse_sif(legacy_xml)
        parsed_layer = next(iter(parsed))
        self.assertIsInstance(parsed_layer, XorPatternLayer)
        self.assertEqual(parsed_layer.origin.value.data, (1.0, 2.0))

    def test_native_type_is_registered(self):
        registry = registered_layers()
        self.assertIs(registry["xor_pattern"], XorPatternLayer)

    def test_legacy_class_alias_is_same_class(self):
        self.assertIs(XORPatternLayer, XorPatternLayer)
        from synpyg.layer import XorPatternLayer as LegacyXorPatternLayer
        from synpyg.layer import XORPatternLayer as LegacyAcronymLayer

        self.assertIs(LegacyXorPatternLayer, XorPatternLayer)
        self.assertIs(LegacyAcronymLayer, XorPatternLayer)

    def test_spelling_factory_alias(self):
        canvas = Canvas()
        snake = canvas.add_xor_pattern_layer("Canonical")
        no_separator = canvas.add_xorpattern_layer("Alias")
        self.assertIsInstance(snake, XorPatternLayer)
        self.assertIsInstance(no_separator, XorPatternLayer)
        self.assertEqual([layer.desc for layer in canvas], ["Canonical", "Alias"])


class NoiseDistortFactoryTests(unittest.TestCase):
    def test_canvas_and_group_factories(self):
        canvas = Canvas()
        top = canvas.add_noise_distort_layer(
            "Top noise", displacement=(0.1, 0.2), random_seed=4
        )
        group = canvas.add_group_layer("Nested")
        nested = group.add_noise_distort_layer("Nested noise", detail=7)

        self.assertIsInstance(top, NoiseDistortLayer)
        self.assertIsInstance(nested, NoiseDistortLayer)
        self.assertEqual(top.seed.value.data, 4)
        self.assertEqual(nested.detail.value.data, 7)
        self.assertEqual(len(list(group)), 1)

    def test_legacy_layer_import_resolves_noise_distort(self):
        from synpyg.layer import NoiseDistortLayer as LegacyNoiseDistortLayer

        self.assertIs(LegacyNoiseDistortLayer, NoiseDistortLayer)

    def test_all_new_native_types_are_registered(self):
        registry = registered_layers()
        self.assertIs(registry["noise_distort"], NoiseDistortLayer)
        self.assertIs(registry["xor_pattern"], XorPatternLayer)


if __name__ == "__main__":
    unittest.main()
