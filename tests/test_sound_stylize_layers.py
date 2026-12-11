"""Tests for the Sound, Bevel and Shade layer implementations."""

import os
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.layer import SoundLayer
from synpyg.stylize import BevelLayer, ShadeLayer
from synpyg.xmlio import parse_sif, registered_layers


class SoundLayerTests(unittest.TestCase):
    def test_native_type_version_and_parameter_kinds(self):
        layer = SoundLayer()
        self.assertEqual(layer.layer_type, "sound")
        self.assertEqual(layer.version, "0.1")
        self.assertEqual(layer.filename.name, "filename")
        self.assertEqual(layer.delay.name, "delay")
        self.assertEqual(layer.volume.name, "volume")

    def test_pathlike_filename_and_file_path_alias(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "voice.wav"
            layer = SoundLayer(filename=path, delay="1.5s", volume=0.75)
            self.assertEqual(layer.filename.value.data, os.fspath(path))
            self.assertEqual(layer.file_path.value.data, os.fspath(path))
            self.assertEqual(layer.delay.value.data, 1.5)
            self.assertEqual(layer.volume.value.data, 0.75)

    def test_filename_alias_conflict_is_rejected(self):
        with self.assertRaises(TypeError):
            SoundLayer(filename="a.wav", file_path="b.wav")

    def test_sound_xml_round_trip_and_native_names(self):
        canvas = Canvas()
        layer = canvas.add_sound_layer("audio/voice.ogg", "Voice", delay="250ms", volume=0.5)
        xml = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        self.assertIn('type="sound"', xml)
        self.assertIn('name="filename"', xml)
        self.assertIn('name="delay"', xml)
        self.assertIn('name="volume"', xml)
        parsed = parse_sif(xml).first_child()
        self.assertIsInstance(parsed, SoundLayer)
        self.assertEqual(parsed.filename.value.data, "audio/voice.ogg")
        self.assertEqual(parsed.delay.value.data, 0.25)
        self.assertEqual(parsed.volume.value.data, 0.5)
        self.assertEqual(parsed.desc, "Voice")

    def test_sound_factory_inside_group(self):
        group = Canvas().add_group_layer("Audio")
        layer = group.add_sound_layer("music.wav", "Music")
        self.assertIsInstance(layer, SoundLayer)
        self.assertIs(group.first_child(), layer)


class StylizeLayerTests(unittest.TestCase):
    def test_bevel_native_fields_and_version(self):
        layer = BevelLayer(
            "Bevel",
            blur_type=BevelLayer.TYPE_FAST_GAUSSIAN,
            hi_color=(1, 1, 1, 1),
            lo_color=(0, 0, 0, 1),
            light_angle=135,
            depth_of_bevel=0.2,
            softness=0.1,
            use_luma=True,
            solid=False,
        )
        self.assertEqual(layer.layer_type, "bevel")
        self.assertEqual(layer.version, "0.3")
        self.assertEqual(layer.type.value.data, 1)
        self.assertEqual(layer.color1.value.data, (1, 1, 1, 1))
        self.assertEqual(layer.color2.value.data, (0, 0, 0, 1))
        self.assertEqual(layer.angle.value.data, 135.0)
        self.assertEqual(layer.depth.value.data, 0.2)
        self.assertTrue(layer.use_luma.value.data)
        self.assertFalse(layer.solid.value.data)

    def test_bevel_alias_conflicts_are_rejected(self):
        with self.assertRaises(TypeError):
            BevelLayer(type=1, blur_type=2)
        with self.assertRaises(TypeError):
            BevelLayer(color1=(1, 1, 1, 1), hi_color=(0, 0, 0, 1))

    def test_bevel_xml_round_trip(self):
        canvas = Canvas()
        layer = canvas.add_bevel_layer(
            "Emboss",
            type=BevelLayer.TYPE_DISC,
            color1=(1, 0.9, 0.7, 1),
            color2=(0.1, 0.1, 0.15, 1),
            angle=45,
            depth=0.3,
            softness=0.08,
            use_luma=True,
            solid=True,
        )
        layer.fake_origin = (0, 0)
        xml = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        for native_name in ("type", "color1", "color2", "angle", "depth", "softness", "use_luma", "solid", "fake_origin"):
            self.assertIn(f'name="{native_name}"', xml)
        parsed = parse_sif(xml).first_child()
        self.assertIsInstance(parsed, BevelLayer)
        self.assertEqual(parsed.version, "0.3")
        self.assertEqual(parsed.color1.value.data, (1.0, 0.9, 0.7, 1.0))
        self.assertTrue(parsed.solid.value.data)

    def test_shade_native_fields_and_version(self):
        layer = ShadeLayer(
            "Drop shadow",
            color=(0, 0, 0, 0.8),
            offset=(0.2, -0.2),
            size=(0.1, 0.1),
            blur_type=ShadeLayer.TYPE_BOX,
            invert=True,
        )
        self.assertEqual(layer.layer_type, "shade")
        self.assertEqual(layer.version, "0.2")
        self.assertEqual(layer.origin.value.data, (0.2, -0.2))
        self.assertEqual(layer.offset.value.data, (0.2, -0.2))
        self.assertEqual(layer.type.value.data, 0)
        self.assertTrue(layer.invert.value.data)

    def test_shade_xml_uses_origin_and_parses_legacy_offset(self):
        canvas = Canvas()
        canvas.add_shade_layer("Shadow", offset=(0.4, -0.3), size=(0.2, 0.2))
        xml = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        self.assertIn('name="origin"', xml)
        self.assertNotIn('name="offset"', xml)
        parsed = parse_sif(xml).first_child()
        self.assertIsInstance(parsed, ShadeLayer)
        self.assertEqual(parsed.origin.value.data, (0.4, -0.3))

        legacy_xml = xml.replace('name="origin"', 'name="offset"')
        legacy = parse_sif(legacy_xml).first_child()
        self.assertIsInstance(legacy, ShadeLayer)
        self.assertEqual(legacy.origin.value.data, (0.4, -0.3))

    def test_stylize_group_factories(self):
        group = Canvas().add_group_layer("Effects")
        bevel = group.add_bevel_layer("Bevel")
        shade = group.add_shade_layer("Shade")
        self.assertIsInstance(bevel, BevelLayer)
        self.assertIsInstance(shade, ShadeLayer)
        self.assertEqual(list(group), [bevel, shade])

    def test_layer_module_legacy_imports(self):
        from synpyg.layer import BevelLayer as LegacyBevelLayer
        from synpyg.layer import ShadeLayer as LegacyShadeLayer

        self.assertIs(LegacyBevelLayer, BevelLayer)
        self.assertIs(LegacyShadeLayer, ShadeLayer)

    def test_registered_types(self):
        registered = registered_layers()
        self.assertIs(registered["sound"], SoundLayer)
        self.assertIs(registered["bevel"], BevelLayer)
        self.assertIs(registered["shade"], ShadeLayer)


if __name__ == "__main__":
    unittest.main()
