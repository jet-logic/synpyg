import unittest
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.blurs import BlurLayer
from synpyg.fractals import JuliaLayer, MandelbrotLayer, MetaballsLayer
from synpyg.filters import SuperSampleLayer
from synpyg.layer import (
    DuplicateLayer,
    FilterGroupLayer,
    GroupLayer,
    SwitchLayer,
)
from synpyg.ref import Ref
from synpyg.value import DynamicList, Gradient, Real, Vector
from synpyg.valuenode import DuplicateIndex
from synpyg.xmlio import parse_sif, registered_layers


class GeneratorAndContainerLayerTests(unittest.TestCase):
    def _round_trip(self, canvas):
        element = canvas.to_xml_element(ET)
        source = ET.tostring(element, encoding="unicode")
        return parse_sif(source)

    def test_super_sample_has_native_type_defaults_and_round_trips(self):
        canvas = Canvas()
        layer = canvas.add_super_sample_layer("AA")
        self.assertEqual((layer.layer_type, layer.version), ("super_sample", "0.2"))
        self.assertEqual((layer.width.value.data, layer.height.value.data), (2, 2))
        parsed = self._round_trip(canvas)
        self.assertEqual(list(parsed)[0].layer_type, "super_sample")
        self.assertEqual(list(parsed)[0].width.value.data, 2)
        self.assertEqual(list(parsed)[0].height.value.data, 2)

    def test_mandelbrot_schema_and_round_trip(self):
        canvas = Canvas()
        layer = canvas.add_mandelbrot_layer(
            "Mandelbrot",
            iterations=512,
            bailout=4,
            shade_inside=True,
            gradient_inside=Gradient([(0, (0, 0, 0, 1)), (1, (1, 1, 1, 1))]),
            scale_outside=0.5,
        )
        self.assertIsInstance(layer, MandelbrotLayer)
        self.assertEqual((layer.layer_type, layer.version), ("mandelbrot", "0.2"))
        parsed = self._round_trip(canvas)
        self.assertIsInstance(list(parsed)[0], MandelbrotLayer)
        self.assertEqual(list(parsed)[0].iterations.value.data, 512)
        self.assertEqual(list(parsed)[0].bailout.value.data, 4)
        self.assertEqual(list(parsed)[0].scale_outside.value.data, 0.5)
        self.assertEqual(len(list(parsed)[0].gradient_inside.value.stops), 2)

    def test_julia_schema_and_round_trip(self):
        canvas = Canvas()
        layer = canvas.add_julia_layer(
            "Julia",
            inside_color=(0, 0, 0, 1),
            outside_color=(1, 1, 1, 1),
            iterations=300,
            seed_point=(0.25, -0.5),
            color_cycle=True,
            smooth_outside=True,
        )
        self.assertIsInstance(layer, JuliaLayer)
        self.assertEqual((layer.layer_type, layer.version), ("julia", "0.2"))
        parsed = list(self._round_trip(canvas))[0]
        self.assertIsInstance(parsed, JuliaLayer)
        self.assertEqual(parsed.iterations.value.data, 300)
        self.assertEqual(parsed.seed_point.value.data, (0.25, -0.5))
        self.assertTrue(parsed.color_cycle.value.data)

    def test_metaballs_coerces_python_sequences_to_typed_dynamic_lists(self):
        canvas = Canvas()
        layer = canvas.add_metaballs_layer(
            "Metaballs",
            gradient=[(0, (0, 0, 0, 1)), (1, (1, 0, 0, 1))],
            balls=[(0, 0), (1, 2)],
            radii=[1, 2],
            weights=[0.5, 1.5],
            gradient_left=0.1,
            gradient_right=0.9,
            positive_only=True,
        )
        self.assertIsInstance(layer, MetaballsLayer)
        self.assertEqual(layer.balls.value.type, "vector")
        self.assertTrue(all(isinstance(v, Vector) for v in layer.balls.value.items))
        self.assertEqual(layer.radii.value.type, "real")
        self.assertTrue(all(isinstance(v, Real) for v in layer.radii.value.items))
        self.assertEqual(layer.weights.value.type, "real")
        parsed = list(self._round_trip(canvas))[0]
        self.assertIsInstance(parsed, MetaballsLayer)
        self.assertEqual(parsed.balls.value.type, "vector")
        self.assertEqual([v.data for v in parsed.balls.value.items], [(0.0, 0.0), (1.0, 2.0)])
        self.assertEqual([v.data for v in parsed.radii.value.items], [1.0, 2.0])
        self.assertEqual(parsed.gradient_left.value.data, 0.1)
        self.assertTrue(parsed.positive_only.value.data)

    def test_metaballs_rejects_wrong_dynamic_list_item_type(self):
        canvas = Canvas()
        layer = canvas.add_metaballs_layer("Metaballs")
        with self.assertRaises(ValueError):
            layer.balls = DynamicList([Real(1)], type="real")
        with self.assertRaises(ValueError):
            layer.radii = DynamicList([Vector((1, 2))], type="vector")

    def test_duplicate_layer_uses_duplicate_index_value_node(self):
        canvas = Canvas()
        layer = canvas.add_duplicate_layer("Copies", start=1, end=5, step=2)
        self.assertIsInstance(layer, DuplicateLayer)
        self.assertEqual((layer.layer_type, layer.version), ("duplicate", "0.1"))
        self.assertIsInstance(layer.index.value, DuplicateIndex)
        node = layer.index.value
        self.assertEqual([node.links[k].data for k in ("from", "to", "step")], [1, 5, 2])
        parsed = list(self._round_trip(canvas))[0]
        self.assertIsInstance(parsed, DuplicateLayer)
        self.assertIsInstance(parsed.index.value, DuplicateIndex)
        self.assertEqual([parsed.index.value.links[k].data for k in ("from", "to", "step")], [1, 5, 2])

    def test_duplicate_index_can_be_created_from_a_sequence(self):
        node = DuplicateIndex.check_value((3, -3, 0.5))
        self.assertEqual([node.links[k].data for k in ("from", "to", "step")], [3, -3, 0.5])

    def test_switch_is_a_canvas_container_and_round_trips(self):
        canvas = Canvas()
        layer = canvas.add_switch_layer("Animation", active_layer_name="walk")
        self.assertIsInstance(layer, SwitchLayer)
        self.assertIsInstance(layer, GroupLayer)
        self.assertEqual((layer.layer_type, layer.version), ("switch", "0.0"))
        layer.add_solid_color_layer("walk")
        layer.add_solid_color_layer("run")
        parsed = list(self._round_trip(canvas))[0]
        self.assertIsInstance(parsed, SwitchLayer)
        self.assertEqual(parsed.active_layer_name.value.data, "walk")
        self.assertEqual([child.desc for child in parsed], ["walk", "run"])

    def test_filter_group_is_a_canvas_container_and_round_trips(self):
        canvas = Canvas()
        layer = canvas.add_filter_group_layer("Combined filter")
        self.assertIsInstance(layer, FilterGroupLayer)
        self.assertIsInstance(layer, GroupLayer)
        self.assertEqual((layer.layer_type, layer.version), ("filter_group", "0.1"))
        layer.add_blur_layer("Blur")
        parsed = list(self._round_trip(canvas))[0]
        self.assertIsInstance(parsed, FilterGroupLayer)
        self.assertIsInstance(list(parsed)[0], BlurLayer)

    def test_all_requested_layer_types_are_registered(self):
        registry = registered_layers()
        expected = {
            "super_sample": SuperSampleLayer,
            "switch": SwitchLayer,
            "mandelbrot": MandelbrotLayer,
            "duplicate": DuplicateLayer,
            "julia": JuliaLayer,
            "metaballs": MetaballsLayer,
            "filter_group": FilterGroupLayer,
        }
        for name, cls in expected.items():
            with self.subTest(name=name):
                self.assertIn(name, registry)
                self.assertIs(registry[name], cls)

    def test_group_layer_exposes_generator_and_container_helpers(self):
        canvas = Canvas()
        group = canvas.add_group_layer("nested")
        self.assertIsInstance(group.add_mandelbrot_layer(), MandelbrotLayer)
        self.assertIsInstance(group.add_julia_layer(), JuliaLayer)
        self.assertIsInstance(group.add_metaballs_layer(), MetaballsLayer)
        self.assertIsInstance(group.add_super_sample_layer(), SuperSampleLayer)
        self.assertIsInstance(group.add_duplicate_layer(), DuplicateLayer)
        self.assertIsInstance(group.add_switch_group_layer(), SwitchLayer)
        self.assertIsInstance(group.add_filter_group_layer(), FilterGroupLayer)

    def test_duplicate_index_ref_links_survive_serialization(self):
        canvas = Canvas()
        from_value = Real(1, id="from_value")
        canvas.export("from_value", from_value)
        duplicate = DuplicateIndex(start=Ref(from_value), end=Real(4), step=Real(1))
        layer = canvas.add_duplicate_layer("Duplicates", index=duplicate)
        xml = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        self.assertIn('use="from_value"', xml)
        parsed = parse_sif(xml)
        self.assertIsInstance(list(parsed)[0].index.value.links["from"], Ref)


if __name__ == "__main__":
    unittest.main()
