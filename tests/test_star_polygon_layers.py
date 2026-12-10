import unittest
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.layer import PolygonLayer, StarLayer
from synpyg.value import Angle, Boolean, Color, DynamicList, Integer, Real, Vector
from synpyg.xmlio import parse_sif, registered_layers


class StarLayerTests(unittest.TestCase):
    def test_star_layer_is_registered_and_uses_synfig_version(self):
        self.assertIs(registered_layers()["star"], StarLayer)
        layer = StarLayer("Five-point star")
        self.assertEqual(layer.layer_type, "star")
        self.assertEqual(layer.version, "0.1")
        self.assertEqual(layer.desc, "Five-point star")

    def test_star_parameters_serialize_using_native_synfig_names(self):
        layer = StarLayer("Star")
        layer.color = (1, 0.5, 0, 1)
        layer.origin = (0.25, -0.5)
        layer.invert = False
        layer.antialias = True
        layer.feather = 0.0
        layer.blurtype = 1
        layer.winding_style = 0
        layer.outer_radius = 1.5
        layer.inner_radius = 0.5
        layer.angle = 90
        layer.points = 5
        layer.regular_polygon = False

        element = layer.to_xml_element(ET)
        params = {p.get("name"): p[0] for p in element.findall("param")}
        self.assertEqual(element.get("type"), "star")
        self.assertEqual(element.get("version"), "0.1")
        self.assertIn("radius1", params)
        self.assertIn("radius2", params)
        self.assertNotIn("outer_radius", params)
        self.assertNotIn("inner_radius", params)
        self.assertIsInstance(layer.radius1.value, Real)
        self.assertIsInstance(layer.radius2.value, Real)
        self.assertIsInstance(layer.angle.value, Angle)
        self.assertIsInstance(layer.points.value, Integer)
        self.assertIsInstance(layer.regular_polygon.value, Boolean)
        self.assertEqual(params["radius1"].get("value"), "1.5")
        self.assertEqual(params["radius2"].get("value"), "0.5")
        self.assertEqual(params["angle"].get("value"), "90")
        self.assertEqual(params["points"].get("value"), "5")

    def test_radius_aliases_reference_the_native_param_properties(self):
        layer = StarLayer()
        layer.radius1 = 2
        layer.radius2 = 0.75
        self.assertIs(layer.outer_radius, layer.radius1)
        self.assertIs(layer.inner_radius, layer.radius2)
        layer.outer_radius = 3
        layer.inner_radius = 1
        self.assertEqual(layer.radius1.value.data, 3.0)
        self.assertEqual(layer.radius2.value.data, 1.0)

    def test_parser_reads_and_round_trips_star_layer(self):
        source = """<canvas version="1.2" width="100" height="100" fps="24">
          <layer type="star" active="true" version="0.1" desc="Star">
            <param name="color"><color><r>1</r><g>0</g><b>0</b><a>1</a></color></param>
            <param name="origin"><vector><x>0.25</x><y>-0.5</y></vector></param>
            <param name="invert"><bool value="false"/></param>
            <param name="antialias"><bool value="true"/></param>
            <param name="feather"><real value="0.5"/></param>
            <param name="blurtype"><integer value="1"/></param>
            <param name="winding_style"><integer value="0"/></param>
            <param name="radius1"><real value="1.5"/></param>
            <param name="radius2"><real value="0.5"/></param>
            <param name="angle"><angle value="90"/></param>
            <param name="points"><integer value="5"/></param>
            <param name="regular_polygon"><bool value="false"/></param>
          </layer>
        </canvas>"""
        canvas = parse_sif(source)
        layer = canvas.first_child()
        self.assertIsInstance(layer, StarLayer)
        self.assertEqual(layer.radius1.value.data, 1.5)
        self.assertEqual(layer.outer_radius.value.data, 1.5)
        self.assertEqual(layer.inner_radius.value.data, 0.5)
        self.assertEqual(layer.points.value.data, 5)
        serialized = canvas.to_xml_element(ET)
        round_tripped = parse_sif(ET.tostring(serialized, encoding="unicode"))
        self.assertEqual(round_tripped.first_child().angle.value.data, 90.0)
        self.assertFalse(round_tripped.first_child().regular_polygon.value.data)


class PolygonLayerTests(unittest.TestCase):
    def test_polygon_layer_is_registered_and_uses_synfig_version(self):
        self.assertIs(registered_layers()["polygon"], PolygonLayer)
        layer = PolygonLayer("Legacy polygon")
        self.assertEqual(layer.layer_type, "polygon")
        self.assertEqual(layer.version, "0.1")

    def test_polygon_points_constructor_builds_vector_dynamic_list(self):
        layer = PolygonLayer("Triangle", points=[(0, 0), (2, 0), (1, 2)])
        self.assertIsInstance(layer.vector_list.value, DynamicList)
        self.assertEqual(layer.vector_list.value.type, "vector")
        self.assertEqual(
            [point.data for point in layer.vector_list.value.items],
            [(0.0, 0.0), (2.0, 0.0), (1.0, 2.0)],
        )

    def test_polygon_serializes_native_vector_list_xml(self):
        layer = PolygonLayer(
            "Quad",
            points=[(-0.8, 0.8), (-0.8, -0.2), (0.2, -0.2), (0.2, 0.8)],
        )
        layer.color = (0, 0, 0, 1)
        layer.origin = (0.1, -0.1)
        layer.invert = False
        layer.antialias = True
        layer.feather = 0
        layer.blurtype = 1
        layer.winding_style = 0

        element = layer.to_xml_element(ET)
        vector_list = element.find("param[@name='vector_list']/dynamic_list")
        self.assertIsNotNone(vector_list)
        self.assertEqual(vector_list.get("type"), "vector")
        self.assertEqual(len(vector_list.findall("entry/vector")), 4)
        self.assertEqual(vector_list.findtext("entry[1]/vector/x"), "-0.8")
        self.assertEqual(vector_list.findtext("entry[4]/vector/y"), "0.8")

    def test_polygon_points_accepts_dynamic_list_and_checks_type(self):
        source = DynamicList([Vector((0, 0)), Vector((1, 0)), Vector((0, 1))])
        layer = PolygonLayer()
        layer.points = source
        self.assertEqual(layer.vector_list.value.type, "vector")
        self.assertEqual(len(layer.vector_list.value.items), 3)
        with self.assertRaisesRegex(ValueError, "type 'vector'"):
            layer.points = DynamicList([Vector((0, 0))], type="bline")

    def test_parser_reads_and_round_trips_polygon_example_vocabulary(self):
        source = """<canvas version="1.2" width="100" height="100" fps="24">
          <layer type="polygon" active="true" version="0.1" desc="Quad">
            <param name="color"><color><r>0</r><g>0</g><b>0</b><a>1</a></color></param>
            <param name="origin"><vector><x>0.1</x><y>-0.1</y></vector></param>
            <param name="invert"><bool value="false"/></param>
            <param name="antialias"><bool value="true"/></param>
            <param name="feather"><real value="0"/></param>
            <param name="blurtype"><integer value="1"/></param>
            <param name="winding_style"><integer value="0"/></param>
            <param name="vector_list">
              <dynamic_list type="vector">
                <entry><vector><x>-0.8</x><y>0.8</y></vector></entry>
                <entry><vector><x>-0.8</x><y>-0.2</y></vector></entry>
                <entry><vector><x>0.2</x><y>-0.2</y></vector></entry>
                <entry><vector><x>0.2</x><y>0.8</y></vector></entry>
              </dynamic_list>
            </param>
          </layer>
        </canvas>"""
        canvas = parse_sif(source)
        layer = canvas.first_child()
        self.assertIsInstance(layer, PolygonLayer)
        self.assertEqual(layer.vector_list.value.type, "vector")
        self.assertEqual(len(layer.points.value.items), 4)
        saved = canvas.to_xml_element(ET)
        round_trip = parse_sif(ET.tostring(saved, encoding="unicode"))
        self.assertEqual(
            [point.data for point in round_trip.first_child().points.value.items],
            [(-0.8, 0.8), (-0.8, -0.2), (0.2, -0.2), (0.2, 0.8)],
        )

    def test_factories_can_insert_star_and_polygon_before_existing_layer(self):
        canvas = Canvas()
        existing = canvas.add_circle_layer("Existing")

        star = canvas.add_star_layer("Star", before=existing)
        polygon = canvas.add_polygon_layer(
            "Polygon", before=existing, points=[(0, 0), (1, 0), (0, 1)]
        )

        self.assertEqual(list(canvas), [star, polygon, existing])

    def test_canvas_and_group_factories_insert_both_shape_layers(self):
        canvas = Canvas()
        star = canvas.add_star_layer("Star")
        polygon = canvas.add_polygon_layer("Polygon", points=[(0, 0), (1, 0), (0, 1)])
        group = canvas.add_group_layer("Nested")
        nested_star = group.add_star_layer("Nested star")
        nested_polygon = group.add_polygon_layer(
            "Nested polygon", points=[(0, 0), (2, 0), (1, 1)]
        )
        self.assertEqual(list(canvas), [star, polygon, group])
        self.assertEqual(list(group), [nested_star, nested_polygon])
        self.assertIsInstance(star, StarLayer)
        self.assertIsInstance(polygon, PolygonLayer)
        root = canvas.to_xml_element(ET)
        self.assertEqual(
            [child.get("type") for child in root.findall("layer")],
            ["star", "polygon", "group"],
        )


if __name__ == "__main__":
    unittest.main()
