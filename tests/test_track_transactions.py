"""Regression tests for atomic track-action finalization."""

import unittest

from synpyg.track.action import Add, Par, Seq, To
from synpyg.track.track import Track
from synpyg.value import Real


class FailingTarget:
    """A simple duck-typed target that fails after recording a call."""

    def __init__(self):
        self.calls = []

    def add_keyframe(self, time, value, **kwargs):
        self.calls.append((time, value, kwargs))
        raise RuntimeError("target rejected keyframe")


class SlotOnlyFailingTarget:
    """A target that must implement the explicit snapshot protocol."""

    __slots__ = ()

    def add_keyframe(self, time, value, **kwargs):
        raise RuntimeError("must not be called")


class TrackActionTransactionTests(unittest.TestCase):
    def test_failed_multi_target_to_restores_earlier_animated_target(self):
        animated = Real.new_animated().add_keyframe(0, 0.0)
        original_list = animated.waypoints
        original_waypoints = tuple(animated.waypoints)
        failing = FailingTarget()
        track = Track()

        with self.assertRaisesRegex(RuntimeError, "target rejected"):
            track << To((animated, failing), 10.0, dur=1.0)

        self.assertIs(animated.waypoints, original_list)
        self.assertEqual(tuple(animated.waypoints), original_waypoints)
        self.assertIs(animated.waypoints[0], original_waypoints[0])
        self.assertEqual(animated.waypoints[0].value.data, 0.0)
        self.assertEqual(failing.calls, [])
        self.assertEqual(track.current_time, 0.0)

    def test_failed_nested_seq_and_par_restore_all_descendant_targets(self):
        first = Real.new_animated().add_keyframe(0, 0.0)
        second = Real.new_animated().add_keyframe(0, 1.0)
        first_original = tuple(first.waypoints)
        second_original = tuple(second.waypoints)
        failing = FailingTarget()
        track = Track()

        action = Seq(
            To(first, 10.0, dur=1.0),
            Par(
                To(second, 20.0, dur=1.0),
                To(failing, 30.0, dur=1.0),
            ),
        )
        with self.assertRaisesRegex(RuntimeError, "target rejected"):
            track << action

        self.assertEqual(tuple(first.waypoints), first_original)
        self.assertEqual(tuple(second.waypoints), second_original)
        self.assertEqual(first.waypoints[0].value.data, 0.0)
        self.assertEqual(second.waypoints[0].value.data, 1.0)
        self.assertEqual(failing.calls, [])
        self.assertEqual(track.current_time, 0.0)

    def test_failed_add_restores_existing_merged_waypoint_in_place(self):
        animated = Real.new_animated()
        animated.add_keyframe(0, 1.0)
        animated.add_keyframe(1, 10.0)
        original_list = animated.waypoints
        existing = animated.waypoints[-1]
        existing_attributes = existing.__dict__.copy()
        failing = FailingTarget()
        track = Track()

        with self.assertRaisesRegex(RuntimeError, "target rejected"):
            track << Add((animated, failing), 5.0, dur=1.0)

        self.assertIs(animated.waypoints, original_list)
        self.assertIs(animated.waypoints[-1], existing)
        self.assertEqual(existing.__dict__, existing_attributes)
        self.assertEqual(existing.value.data, 10.0)
        self.assertEqual(failing.calls, [])
        self.assertEqual(track.current_time, 0.0)

    def test_unsnapshotable_target_fails_before_any_target_is_mutated(self):
        animated = Real.new_animated().add_keyframe(0, 0.0)
        original_list = animated.waypoints
        original_waypoints = tuple(animated.waypoints)
        track = Track()

        with self.assertRaisesRegex(TypeError, "implement _snapshot_action_state"):
            track << To((animated, SlotOnlyFailingTarget()), 10.0, dur=1.0)

        self.assertIs(animated.waypoints, original_list)
        self.assertEqual(tuple(animated.waypoints), original_waypoints)
        self.assertEqual(track.current_time, 0.0)

    def test_successful_multi_target_action_commits_all_targets_and_clock(self):
        first = Real.new_animated().add_keyframe(0, 0.0)
        second = Real.new_animated().add_keyframe(0, 1.0)
        track = Track()

        track << To((first, second), 10.0, dur=0.5)

        self.assertEqual(first.waypoints[-1].value.data, 10.0)
        self.assertEqual(second.waypoints[-1].value.data, 10.0)
        self.assertEqual(track.current_time, 0.5)


if __name__ == "__main__":
    unittest.main()
