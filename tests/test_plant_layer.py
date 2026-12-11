"""Tests for the native Synfig Plant layer."""

import unittest
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.shapes import PlantLayer
from synpyg.layer import PlantLayer as LegacyPlantLayer
from synpyg.value import Angle, Boolean, Gradient, Integer, Real, Spline, Vector
from synpyg.xmlio import parse_sif, registered_layers


class PlantLayerTests(unittest.TestCase):
    def make_gradient(self):
        return Gradient(
            [
                (0.0, (0.05, 0.2, 0.03, 1.0)),
                (1.0, (0.2, 0.6, 0.1, 1.0)),
            ]
        )

    def make_spline(self):
        return Spline(
            points=[
                (0.0, 0.0),
                (0.5, 1.0),
                (1.0, 0.0),
            ],
            loop=False,
        )

    def test_layer_uses_native_type_and_version(self):
        layer = PlantLayer("Tree")
        self.assertEqual(layer.layer_type, "plant")
        self.assertEqual(layer.version, "0.1")
        self.assertEqual(layer.desc, "Tree")

    def test_native_parameter_types(self):
        layer = PlantLayer(
            "Tree",
            bline=self.make_spline(),
            origin=(1, 2),
            gradient=self.make_gradient(),
            split_angle=12,
            gravity=(0, -0.1),
            velocity=0.3,
            perp_velocity=0.05,
            size=0.02,
            size_as_alpha=True,
            reverse=False,
            step=0.01,
            seed=12345,
            splits=4,
            sprouts=8,
            random_factor=0.2,
            drag=0.1,
            use_width=True,
        )

        self.assertIsInstance(layer.bline.value, Spline)
        self.assertIsInstance(layer.origin.value, Vector)
        self.assertIsInstance(layer.gradient.value, Gradient)
        self.assertIsInstance(layer.split_angle.value, Angle)
        self.assertIsInstance(layer.gravity.value, Vector)
        self.assertIsInstance(layer.velocity.value, Real)
        self.assertIsInstance(layer.perp_velocity.value, Real)
        self.assertIsInstance(layer.size.value, Real)
        self.assertIsInstance(layer.size_as_alpha.value, Boolean)
        self.assertIsInstance(layer.reverse.value, Boolean)
        self.assertIsInstance(layer.step.value, Real)
        self.assertIsInstance(layer.seed.value, Integer)
        self.assertIsInstance(layer.splits.value, Integer)
        self.assertIsInstance(layer.sprouts.value, Integer)
        self.assertIsInstance(layer.random_factor.value, Real)
        self.assertIsInstance(layer.drag.value, Real)
        self.assertIsInstance(layer.use_width.value, Boolean)

    def test_friendly_aliases_map_to_native_fields(self):
        layer = PlantLayer(
            "Tree",
            vertices=[(0, 0), (1, 1)],
            tangential_velocity=0.4,
            perpendicular_velocity=0.2,
            stem_size=0.03,
        )

        self.assertIsInstance(layer.bline.value, Spline)
        self.assertIs(layer.vertices, layer.bline)
        self.assertEqual(layer.velocity.value.data, 0.4)
        self.assertIs(layer.tangential_velocity, layer.velocity)
        self.assertEqual(layer.perp_velocity.value.data, 0.2)
        self.assertIs(layer.perpendicular_velocity, layer.perp_velocity)
        self.assertEqual(layer.size.value.data, 0.03)
        self.assertIs(layer.stem_size, layer.size)

    def test_alias_conflicts_are_rejected(self):
        for kwargs in (
            {"bline": [(0, 0)], "vertices": [(1, 1)]},
            {"velocity": 0.3, "tangential_velocity": 0.4},
            {"perp_velocity": 0.1, "perpendicular_velocity": 0.2},
            {"size": 0.02, "stem_size": 0.03},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(TypeError):
                    PlantLayer(**kwargs)

    def test_alias_properties_can_be_assigned_after_construction(self):
        layer = PlantLayer()
        layer.vertices = [(0, 0), (1, 0)]
        layer.tangential_velocity = 0.25
        layer.perpendicular_velocity = 0.05
        layer.stem_size = 0.015

        self.assertIsInstance(layer.bline.value, Spline)
        self.assertEqual(layer.velocity.value.data, 0.25)
        self.assertEqual(layer.perp_velocity.value.data, 0.05)
        self.assertEqual(layer.size.value.data, 0.015)

    def test_serialization_uses_native_sif_parameter_names(self):
        canvas = Canvas()
        layer = canvas.add_plant_layer(
            "Tree",
            vertices=self.make_spline(),
            gradient=self.make_gradient(),
            tangential_velocity=0.3,
            perpendicular_velocity=0.1,
            stem_size=0.025,
            use_width=True,
        )
        element = layer.to_xml_element(ET)
        names = [param.get("name") for param in element.findall("param")]

        self.assertEqual(element.get("type"), "plant")
        self.assertEqual(element.get("version"), "0.1")
        self.assertIn("bline", names)
        self.assertIn("velocity", names)
        self.assertIn("perp_velocity", names)
        self.assertIn("size", names)
        self.assertNotIn("vertices", names)
        self.assertNotIn("tangential_velocity", names)
        self.assertNotIn("perpendicular_velocity", names)
        self.assertNotIn("stem_size", names)

    def test_parser_round_trip_preserves_all_plant_parameters(self):
        canvas = Canvas()
        original = canvas.add_plant_layer(
            "Tree",
            bline=self.make_spline(),
            origin=(0.1, 0.2),
            gradient=self.make_gradient(),
            split_angle=13,
            gravity=(0.2, -0.3),
            velocity=0.31,
            perp_velocity=0.07,
            size=0.018,
            size_as_alpha=True,
            reverse=False,
            step=0.02,
            seed=99123,
            splits=6,
            sprouts=9,
            random_factor=0.25,
            drag=0.12,
            use_width=True,
        )
        xml = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")

        parsed = parse_sif(xml)
        layer = next(iter(parsed))
        self.assertIsInstance(layer, PlantLayer)
        self.assertEqual(layer.layer_type, "plant")
        self.assertEqual(layer.version, "0.1")
        for name in (
            "bline", "origin", "gradient", "split_angle", "gravity",
            "velocity", "perp_velocity", "size", "size_as_alpha", "reverse",
            "step", "seed", "splits", "sprouts", "random_factor", "drag",
            "use_width",
        ):
            with self.subTest(parameter=name):
                actual = ET.tostring(getattr(layer, name).value.to_xml_element(ET))
                expected = ET.tostring(getattr(original, name).value.to_xml_element(ET))
                self.assertEqual(actual, expected)

        saved = ET.tostring(parsed.to_xml_element(ET), encoding="unicode")
        self.assertEqual(ET.tostring(ET.fromstring(xml)), ET.tostring(ET.fromstring(saved)))

    def test_parser_accepts_documentation_facing_parameter_aliases(self):
        canvas = Canvas()
        canvas.add_plant_layer(
            "Alias plant",
            vertices=[(0, 0), (1, 1)],
            tangential_velocity=0.4,
            perpendicular_velocity=0.2,
            stem_size=0.03,
        )
        root = canvas.to_xml_element(ET)
        xml_layer = root.find("layer")
        rename = {
            "bline": "vertices",
            "velocity": "tangential_velocity",
            "perp_velocity": "perpendicular_velocity",
            "size": "stem_size",
        }
        for param in xml_layer.findall("param"):
            param.set("name", rename.get(param.get("name"), param.get("name")))

        parsed = parse_sif(root)
        plant = next(iter(parsed))
        self.assertIsInstance(plant, PlantLayer)
        self.assertEqual(plant.velocity.value.data, 0.4)
        self.assertEqual(plant.perp_velocity.value.data, 0.2)
        self.assertEqual(plant.size.value.data, 0.03)

    def test_registered_layer_type_and_legacy_import(self):
        self.assertIs(registered_layers()["plant"], PlantLayer)
        self.assertIs(LegacyPlantLayer, PlantLayer)

    def test_canvas_and_group_factories(self):
        canvas = Canvas()
        plant = canvas.add_plant_layer("Top-level plant", vertices=[(0, 0), (1, 1)])
        group = canvas.add_group_layer("Group")
        nested = group.add_plant_layer("Nested plant", bline=[(0, 0), (0, 1)])

        self.assertIsInstance(plant, PlantLayer)
        self.assertIsInstance(nested, PlantLayer)
        self.assertEqual(plant.desc, "Top-level plant")
        self.assertEqual(nested.desc, "Nested plant")

    def test_before_insertion_is_honored(self):
        canvas = Canvas()
        first = canvas.add_circle_layer("First")
        last = canvas.add_circle_layer("Last")
        plant = canvas.add_plant_layer("Inserted", before=last)
        self.assertEqual(list(canvas), [first, plant, last])

    def test_plant_layer_does_not_share_state_between_instances(self):
        first = PlantLayer("First", vertices=[(0, 0), (1, 0)])
        second = PlantLayer("Second", vertices=[(0, 0), (0, 1)])
        first.vertices.value.points[0].vertex.data = (5.0, 5.0)
        self.assertEqual(second.vertices.value.points[0].vertex.data, (0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
