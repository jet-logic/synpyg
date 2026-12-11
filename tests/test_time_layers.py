"""Tests for Synfig's Time Loop, Stroboscope and Free Time layers."""

import unittest
from xml.etree import ElementTree as ET

from synpyg.canvas import Canvas
from synpyg.times import FreeTimeLayer, StroboscopeLayer, TimeLoopLayer
from synpyg.value import Boolean, Real, Time
from synpyg.xmlio import parse_sif, registered_layers


class TimeLoopLayerTests(unittest.TestCase):
    def test_native_type_version_and_parameter_kinds(self):
        layer = TimeLoopLayer()
        self.assertEqual(layer.layer_type, "timeloop")
        self.assertEqual(layer.version, "0.2")
        self.assertEqual(layer.link_time.name, "link_time")
        self.assertEqual(layer.local_time.name, "local_time")
        self.assertEqual(layer.duration.name, "duration")
        self.assertEqual(layer.only_for_positive_duration.name, "only_for_positive_duration")
        self.assertEqual(layer.symmetrical.name, "symmetrical")
        self.assertEqual(layer.link_time.kind.value_type, Time)
        self.assertEqual(layer.local_time.kind.value_type, Time)
        self.assertEqual(layer.duration.kind.value_type, Time)
        self.assertEqual(layer.only_for_positive_duration.kind.value_type, Boolean)
        self.assertEqual(layer.symmetrical.kind.value_type, Boolean)

    def test_time_and_boolean_parameters_are_coerced(self):
        layer = TimeLoopLayer(
            link_time="5s",
            local_time="2s",
            duration="1.5s",
            only_for_positive_duration=True,
            symmetrical=False,
        )
        self.assertIsInstance(layer.link_time.value, Time)
        self.assertEqual(layer.link_time.value.data, 5.0)
        self.assertEqual(layer.local_time.value.data, 2.0)
        self.assertEqual(layer.duration.value.data, 1.5)
        self.assertTrue(layer.only_for_positive_duration.value.data)
        self.assertFalse(layer.symmetrical.value.data)

    def test_only_positive_duration_alias(self):
        layer = TimeLoopLayer(only_positive_duration=True)
        self.assertIs(layer.only_positive_duration, layer.only_for_positive_duration)
        self.assertTrue(layer.only_positive_duration.value.data)
        layer.only_positive_duration = False
        self.assertFalse(layer.only_for_positive_duration.value.data)

    def test_conflicting_positive_duration_names_are_rejected(self):
        with self.assertRaisesRegex(TypeError, "specify either"):
            TimeLoopLayer(
                only_positive_duration=True,
                only_for_positive_duration=False,
            )


class StroboscopeLayerTests(unittest.TestCase):
    def test_native_type_version_and_frequency(self):
        layer = StroboscopeLayer("Low frame rate", frequency=4.0)
        self.assertEqual(layer.layer_type, "stroboscope")
        self.assertEqual(layer.version, "0.1")
        self.assertIsInstance(layer.frequency.value, Real)
        self.assertEqual(layer.frequency.value.data, 4.0)
        self.assertEqual(StroboscopeLayer.DEFAULT_FREQUENCY, 2.0)

    def test_frequency_is_written_with_native_parameter_name(self):
        layer = StroboscopeLayer(frequency=8)
        element = layer.to_xml_element(ET)
        self.assertEqual(element.get("type"), "stroboscope")
        self.assertEqual(element.get("version"), "0.1")
        params = element.findall("param")
        self.assertEqual([param.get("name") for param in params], ["frequency"])
        self.assertEqual(params[0][0].tag, "real")


class FreeTimeLayerTests(unittest.TestCase):
    def test_native_type_version_and_time_parameter(self):
        layer = FreeTimeLayer("Retiming", time="2.5s")
        self.assertEqual(layer.layer_type, "freetime")
        self.assertEqual(layer.version, "0.1")
        self.assertEqual(layer.time.name, "time")
        self.assertIsInstance(layer.time.value, Time)
        self.assertEqual(layer.time.value.data, 2.5)

    def test_time_can_be_animated(self):
        layer = FreeTimeLayer()
        animated = Time.new_animated()
        animated.add_keyframe(0, 0)
        animated.add_keyframe(2, 4)
        layer.time = animated
        self.assertIs(layer.time.value, animated)
        self.assertEqual(layer.time.value.kind.value_type, Time)

    def test_animated_time_serializes_and_parses(self):
        canvas = Canvas()
        layer = canvas.add_free_time_layer("Speed ramp")
        animated = Time.new_animated()
        animated.add_keyframe(0, 0)
        animated.add_keyframe(2, 4)
        layer.time = animated

        xml = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        self.assertIn('type="freetime"', xml)
        self.assertIn('name="time"', xml)
        self.assertIn('<animated type="time">', xml)

        parsed = parse_sif(xml).first_child()
        self.assertIsInstance(parsed, FreeTimeLayer)
        self.assertEqual(len(parsed.time.value.waypoints), 2)
        self.assertEqual(parsed.time.value.at(1).data, 2.0)


class TimeLayerIntegrationTests(unittest.TestCase):
    def test_canvas_factories_and_time_loop_alias(self):
        canvas = Canvas()
        first = canvas.add_time_loop_layer(
            "Loop", link_time="5s", local_time="1s", duration="3s", symmetrical=True
        )
        second = canvas.add_timeloop_layer("Another loop", duration="2s")
        self.assertIsInstance(first, TimeLoopLayer)
        self.assertIsInstance(second, TimeLoopLayer)
        self.assertEqual(first.layer_type, "timeloop")
        self.assertEqual(first.link_time.value.data, 5.0)
        self.assertEqual(first.duration.value.data, 3.0)

    def test_canvas_stroboscope_and_freetime_factories(self):
        canvas = Canvas()
        strobe = canvas.add_stroboscope_layer("Strobe", frequency=3)
        free = canvas.add_freetime_layer("Free", time="1s")
        self.assertIsInstance(strobe, StroboscopeLayer)
        self.assertIsInstance(free, FreeTimeLayer)
        self.assertEqual(list(canvas), [strobe, free])

    def test_before_insertion(self):
        canvas = Canvas()
        anchor = canvas.add_solid_color_layer("Anchor")
        loop = canvas.add_timeloop_layer("Loop", before=anchor)
        self.assertEqual(list(canvas), [loop, anchor])

    def test_group_factories(self):
        group = Canvas().add_group_layer("Timing")
        loop = group.add_timeloop_layer("Loop", duration="2s")
        strobe = group.add_stroboscope_layer("Strobe", frequency=6)
        free = group.add_free_time_layer("Free", time=0)
        self.assertIsInstance(loop, TimeLoopLayer)
        self.assertIsInstance(strobe, StroboscopeLayer)
        self.assertIsInstance(free, FreeTimeLayer)
        self.assertEqual(list(group), [loop, strobe, free])

    def test_xml_round_trip_and_registry(self):
        canvas = Canvas()
        canvas.add_timeloop_layer(
            "Cycle",
            link_time="5s",
            local_time="2s",
            duration="1s",
            only_for_positive_duration=True,
            symmetrical=False,
        )
        canvas.add_stroboscope_layer("Strobe", frequency=2.5)
        canvas.add_freetime_layer("Retiming", time="3s")
        xml = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        parsed = parse_sif(xml)
        loop, strobe, free = list(parsed)

        self.assertIsInstance(loop, TimeLoopLayer)
        self.assertIsInstance(strobe, StroboscopeLayer)
        self.assertIsInstance(free, FreeTimeLayer)
        self.assertEqual(loop.version, "0.2")
        self.assertEqual(loop.link_time.value.data, 5.0)
        self.assertEqual(loop.local_time.value.data, 2.0)
        self.assertEqual(loop.duration.value.data, 1.0)
        self.assertTrue(loop.only_for_positive_duration.value.data)
        self.assertFalse(loop.symmetrical.value.data)
        self.assertEqual(strobe.frequency.value.data, 2.5)
        self.assertEqual(free.time.value.data, 3.0)

        registry = registered_layers()
        self.assertIs(registry["timeloop"], TimeLoopLayer)
        self.assertIs(registry["stroboscope"], StroboscopeLayer)
        self.assertIs(registry["freetime"], FreeTimeLayer)


if __name__ == "__main__":
    unittest.main()
