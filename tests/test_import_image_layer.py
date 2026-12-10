import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.grouping import Grouping
from synpyg.layer import CircleLayer, GroupLayer, ImportImageLayer, ImportLayer
from synpyg.value import Integer, Real, String, Time, Vector
from synpyg.xmlio import parse_sif, registered_layers


class ImportImageLayerTests(unittest.TestCase):
    def test_native_import_layer_is_registered(self):
        self.assertIs(registered_layers()["import"], ImportImageLayer)
        self.assertIs(ImportLayer, ImportImageLayer)
        layer = ImportImageLayer("Photo", filename="assets/photo.png")
        self.assertEqual(layer.layer_type, "import")
        self.assertEqual(layer.version, "0.1")
        self.assertEqual(layer.desc, "Photo")
        self.assertEqual(layer.filename.value.data, "assets/photo.png")

    def test_constructor_accepts_pathlike_and_friendly_parameter_aliases(self):
        filename = Path("assets") / "photo.png"
        layer = ImportImageLayer(
            "Photo",
            filename=filename,
            top_left=(-2, 3),
            bottom_right=(2, -3),
            interpolation=1,
            gamma_adjustment=1.25,
            time_offset=0.5,
        )
        self.assertEqual(layer.filename.value.data, os.fspath(filename))
        self.assertIs(layer.top_left, layer.tl)
        self.assertIs(layer.bottom_right, layer.br)
        self.assertIs(layer.gamma_adjustment, layer.gamma_adjust)
        self.assertEqual(layer.tl.value.data, (-2.0, 3.0))
        self.assertEqual(layer.br.value.data, (2.0, -3.0))
        self.assertIsInstance(layer.interpolation.value, Integer)
        self.assertIsInstance(layer.gamma_adjust.value, Real)
        self.assertIsInstance(layer.time_offset.value, Time)

    def test_pathlike_assignment_after_construction_is_normalized(self):
        layer = ImportImageLayer()
        layer.filename = Path("images/shot 01.png")
        self.assertIsInstance(layer.filename.value, String)
        self.assertEqual(layer.filename.value.data, "images/shot 01.png")

    def test_alias_arguments_cannot_be_supplied_twice(self):
        with self.assertRaisesRegex(TypeError, "either tl or top_left"):
            ImportImageLayer(tl=(0, 1), top_left=(0, 1))
        with self.assertRaisesRegex(TypeError, "either br or bottom_right"):
            ImportImageLayer(br=(1, 0), bottom_right=(1, 0))
        with self.assertRaisesRegex(
            TypeError, "either gamma_adjust or gamma_adjustment"
        ):
            ImportImageLayer(gamma_adjust=1, gamma_adjustment=1)

    def test_serialization_uses_native_synfig_parameter_names(self):
        layer = ImportImageLayer(
            "Background",
            filename="../assets/background.png",
            top_left=(-0.5, 0.5),
            bottom_right=(0.5, -0.5),
            interpolation=1,
            gamma_adjustment=1.0,
            time_offset=0.0,
        )
        layer.amount = 0.75
        layer.z_depth = 2.0
        element = layer.to_xml_element(ET)
        params = {p.get("name"): p[0] for p in element.findall("param")}
        self.assertEqual(element.get("type"), "import")
        self.assertEqual(element.get("version"), "0.1")
        self.assertEqual(
            set(params),
            {
                "z_depth", "amount", "tl", "br", "interpolation",
                "gamma_adjust", "filename", "time_offset",
            },
        )
        self.assertEqual(params["filename"].get("value"), "../assets/background.png")
        self.assertEqual(params["tl"].findtext("x"), "-0.5")
        self.assertEqual(params["br"].findtext("y"), "-0.5")
        self.assertEqual(params["interpolation"].get("value"), "1")
        self.assertEqual(params["gamma_adjust"].get("value"), "1")

    def test_parser_reads_and_round_trips_native_import_layer(self):
        source = """<canvas version="1.2" width="100" height="100" fps="24">
          <layer type="import" active="true" version="0.1" desc="Backdrop">
            <param name="tl"><vector><x>-1</x><y>1</y></vector></param>
            <param name="br"><vector><x>1</x><y>-1</y></vector></param>
            <param name="interpolation"><integer value="1"/></param>
            <param name="gamma_adjust"><real value="1.2"/></param>
            <param name="filename"><string>assets/backdrop.png</string></param>
            <param name="time_offset"><time value="12f"/></param>
          </layer>
        </canvas>"""
        canvas = parse_sif(source)
        layer = canvas.first_child()
        self.assertIsInstance(layer, ImportImageLayer)
        self.assertEqual(layer.version, "0.1")
        self.assertEqual(layer.filename.value.data, "assets/backdrop.png")
        self.assertEqual(layer.top_left.value.data, (-1.0, 1.0))
        self.assertEqual(layer.bottom_right.value.data, (1.0, -1.0))
        self.assertAlmostEqual(layer.time_offset.value.data, 0.5)

        serialized = canvas.to_xml_element(ET)
        round_tripped = parse_sif(ET.tostring(serialized, encoding="unicode"))
        reparsed = round_tripped.first_child()
        self.assertEqual(reparsed.filename.value.data, "assets/backdrop.png")
        self.assertEqual(reparsed.time_offset.value.data, 0.5)

    def test_helper_adds_and_positions_import_layer(self):
        canvas = Canvas()
        first = canvas.add_circle_layer("First")
        second = canvas.add_circle_layer("Second")
        imported = canvas.add_import_image_layer(
            Path("assets/portrait.jpg"), "Portrait", before=second,
            top_left=(-1, 1), bottom_right=(1, -1),
        )
        self.assertIsInstance(imported, ImportImageLayer)
        self.assertEqual(imported.filename.value.data, "assets/portrait.jpg")
        self.assertEqual(list(canvas), [first, imported, second])

    def test_add_import_layer_is_alias(self):
        canvas = Canvas()
        layer = canvas.add_import_layer("assets/image.png", "Image")
        self.assertIsInstance(layer, ImportImageLayer)
        self.assertEqual(layer.filename.value.data, "assets/image.png")

    def test_add_image_file_routes_raster_to_native_import_layer(self):
        canvas = Canvas()
        raster = Path("assets/Photo.PNG")
        layer = canvas.add_image_file(raster, "Photo", gamma_adjustment=1.1)
        self.assertIsInstance(layer, ImportImageLayer)
        self.assertEqual(layer.filename.value.data, os.fspath(raster))
        self.assertEqual(layer.gamma_adjustment.value.data, 1.1)

    def test_add_image_file_routes_svg_to_existing_vector_importer(self):
        canvas = Canvas()
        anchor = canvas.add_circle_layer("Anchor")
        svg_path = Path("assets/logo.SvG")
        expected = object()
        with patch.object(Grouping, "add_svg", return_value=expected) as add_svg:
            result = canvas.add_image_file(
                svg_path, "Logo", before=anchor, fps=30.0
            )
        self.assertIs(result, expected)
        add_svg.assert_called_once_with(
            os.fspath(svg_path), "Logo", before=anchor, fps=30.0
        )

    def test_group_layer_can_hold_imported_image_layers(self):
        canvas = Canvas()
        group = canvas.add_group_layer("Assets")
        image = group.add_image_file("assets/texture.webp", "Texture")
        self.assertIsInstance(image, ImportImageLayer)
        self.assertEqual(list(group), [image])

    def test_no_filesystem_access_is_required_to_construct_layer(self):
        missing = Path("does-not-need-to-exist/placeholder.png")
        layer = ImportImageLayer(filename=missing)
        self.assertEqual(layer.filename.value.data, os.fspath(missing))


if __name__ == "__main__":
    unittest.main()
