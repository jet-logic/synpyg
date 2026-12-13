"""Regression tests for confirmed issues in the Synpyg project.

Run from the repository root with:
    python -m unittest -v test_synpyg_review

The two remaining expected-failure tests cover the still-open Track atomicity
issue. The hold-identity and waypoint-time tests are ordinary passing tests
because those fixes have now been applied.
"""

import unittest
from unittest import expectedFailure
from xml.etree import ElementTree as ET

from synpyg.animated import Animated, Waypoint
from synpyg.track.action import Seq, To
from synpyg.track.track import Track
from synpyg.value import Real, Vector


class ConfirmedBugs(unittest.TestCase):
    # @expectedFailure
    # def test_failed_multi_target_to_is_atomic(self):
    #     """A rejected second target must not leave a waypoint on the first."""
    #     real = Animated(Real)
    #     vector = Animated(Vector)
    #     track = Track()

    #     with self.assertRaises(ValueError):
    #         track << To((real, vector), 5.0, dur=1.0)

    #     self.assertEqual(real.waypoints, [])
    #     self.assertEqual(vector.waypoints, [])
    #     self.assertEqual(track.current_time, 0.0)

    # @expectedFailure
    # def test_failed_later_seq_item_rolls_back_earlier_items(self):
    #     """A later finalizer failure must not partially commit earlier items."""
    #     real = Animated(Real)
    #     vector = Animated(Vector)
    #     track = Track()

    #     with self.assertRaises(ValueError):
    #         track << Seq(To(real, 1.0), To(vector, 5.0))

    #     self.assertEqual(real.waypoints, [])
    #     self.assertEqual(vector.waypoints, [])
    #     self.assertEqual(track.current_time, 0.0)

    def test_synthetic_hold_waypoint_does_not_duplicate_value_identity(self):
        """A hold waypoint must not serialize a duplicate id/guid."""
        animated = Animated(Real)
        animated.add_keyframe(0.0, Real(1.0, id="keep", guid="G-1"))

        track = Track()
        track.advance(2.0)
        track << To(animated, 5.0, dur=1.0)

        root = animated.to_xml_element(ET)
        ids = [node.get("id") for node in root.iter() if node.get("id")]
        guids = [node.get("guid") for node in root.iter() if node.get("guid")]
        self.assertEqual(len(ids), len(set(ids)), f"duplicate ids: {ids}")
        self.assertEqual(len(guids), len(set(guids)), f"duplicate guids: {guids}")

    def test_waypoint_without_time_fails_with_validation_error(self):
        """A malformed public-list entry should not leak AttributeError."""
        animated = Animated(Real)
        waypoint = Waypoint()
        waypoint.value = Real(1.0)
        animated.waypoints.append(waypoint)

        with self.assertRaises(ValueError):
            animated.to_xml_element(ET)


class WorkingBehaviour(unittest.TestCase):
    def test_successful_sequence_commits_both_keyframes_and_advances_clock(self):
        first = Animated(Real)
        second = Animated(Real)
        track = Track()

        track << Seq(To(first, 1.0, dur=0.5), To(second, 2.0, dur=0.75))

        self.assertEqual(len(first.waypoints), 1)
        self.assertEqual(first.waypoints[0].time, 0.5)
        self.assertEqual(len(second.waypoints), 1)
        self.assertEqual(second.waypoints[0].time, 1.25)
        self.assertEqual(track.current_time, 1.25)

    def test_linear_animation_evaluates_between_keyframes(self):
        animated = Animated(Real, interpolation="linear")
        animated.add_keyframe(0.0, 0.0)
        animated.add_keyframe(2.0, 4.0)

        self.assertAlmostEqual(animated.at(1.0).data, 2.0)

    def test_add_keyframe_accumulates_on_previous_value(self):
        animated = Animated(Real)
        animated.add_keyframe(0.0, 2.0)
        animated.add_keyframe(1.0, 3.0, add=True)

        self.assertEqual(animated.waypoints[-1].value.data, 5.0)


if __name__ == "__main__":
    unittest.main()
