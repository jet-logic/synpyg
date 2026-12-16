"""Regression tests for symbolic SIF time boundaries (SOT/EOT)."""

import unittest
from xml.etree import ElementTree as ET

from synpyg.timeutil import TimeBoundary, parse_time, tosec
from synpyg.xmlio import SIFParseError, _parse_animated, parse_sif


class SymbolicTimeParsingTests(unittest.TestCase):
    def test_parse_time_preserves_symbolic_boundaries(self):
        self.assertIs(parse_time("SOT"), TimeBoundary.SOT)
        self.assertIs(parse_time("eot"), TimeBoundary.EOT)
        self.assertEqual(parse_time("12f", 24), 0.5)

    def test_tosec_remains_numeric_only(self):
        for token in ("SOT", "EOT"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                tosec(token)

    def test_canvas_time_attributes_keyframes_and_time_values_round_trip(self):
        source = """<canvas version="1.2" fps="24" begin-time="SOT" end-time="EOT">
          <keyframe time="SOT">Start</keyframe>
          <keyframe time="EOT">End</keyframe>
          <layer type="timeloop" version="0.2" active="true">
            <param name="duration"><time value="EOT" /></param>
            <param name="link_time"><time value="SOT" /></param>
          </layer>
        </canvas>"""
        canvas = parse_sif(source)

        self.assertIs(canvas.begin_time, TimeBoundary.SOT)
        self.assertIs(canvas.end_time, TimeBoundary.EOT)
        self.assertIs(canvas.keyframes[0].time, TimeBoundary.SOT)
        self.assertIs(canvas.keyframes[1].time, TimeBoundary.EOT)
        layer = canvas.first_child()
        self.assertIs(layer.duration.value.data, TimeBoundary.EOT)
        self.assertIs(layer.link_time.value.data, TimeBoundary.SOT)

        xml = ET.tostring(canvas.to_xml_element(ET), encoding="unicode")
        self.assertIn('begin-time="SOT"', xml)
        self.assertIn('end-time="EOT"', xml)
        self.assertIn('<keyframe time="SOT"', xml)
        self.assertIn('<keyframe time="EOT"', xml)
        self.assertIn('<time value="EOT"', xml)
        self.assertIn('<time value="SOT"', xml)

    def test_symbolic_waypoints_round_trip_and_require_resolution_for_evaluation(self):
        source = """<animated type="real" interpolation="linear">
          <waypoint time="SOT"><real value="1" /></waypoint>
          <waypoint time="2s"><real value="2" /></waypoint>
          <waypoint time="EOT"><real value="3" /></waypoint>
        </animated>"""
        animation = _parse_animated(
            ET.fromstring(source), fps=24, where="defs/animated"
        )

        self.assertIs(animation.waypoints[0].time, TimeBoundary.SOT)
        self.assertIs(animation.waypoints[-1].time, TimeBoundary.EOT)
        xml = ET.tostring(animation.to_xml_element(ET), encoding="unicode")
        self.assertIn('time="SOT"', xml)
        self.assertIn('time="EOT"', xml)

        with self.assertRaisesRegex(ValueError, "unresolved SOT/EOT"):
            animation.at(1.0)

        animation.resolve_time_boundaries(start_time=0.0, end_time=3.0)
        self.assertEqual(animation.waypoints[0].time, 0.0)
        self.assertEqual(animation.waypoints[-1].time, 3.0)
        self.assertEqual(animation.at(3.0).data, 3.0)

    def test_symbolic_time_interpolation_is_rejected_until_resolved(self):
        from synpyg.kinds import TimeKind

        with self.assertRaisesRegex(ValueError, "resolved before time interpolation"):
            TimeKind().interpolate(TimeBoundary.SOT, TimeBoundary.EOT, 0.5)

    def test_canvas_time_range_includes_symbolic_waypoint_bounds(self):
        source = """<canvas version="1.2" fps="24">
          <layer type="circle" version="0.1" active="true">
            <param name="radius"><animated type="real">
              <waypoint time="SOT"><real value="1" /></waypoint>
              <waypoint time="EOT"><real value="2" /></waypoint>
            </animated></param>
          </layer>
        </canvas>"""
        canvas = parse_sif(source)
        self.assertEqual(
            canvas.time_range(), (TimeBoundary.SOT, TimeBoundary.EOT)
        )
        canvas.fill_time_range()
        self.assertIs(canvas.begin_time, TimeBoundary.SOT)
        self.assertIs(canvas.end_time, TimeBoundary.EOT)

    def test_symbolic_waypoints_must_be_in_timeline_order(self):
        source = """<animated type="real">
          <waypoint time="EOT"><real value="1" /></waypoint>
          <waypoint time="SOT"><real value="2" /></waypoint>
        </animated>"""
        with self.assertRaisesRegex(SIFParseError, "incremental"):
            _parse_animated(ET.fromstring(source), fps=24, where="defs/animated")


if __name__ == "__main__":
    unittest.main()
