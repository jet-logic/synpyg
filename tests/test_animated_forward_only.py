import unittest

from synpyg.animated import Animated, Waypoint
from synpyg.value import Real


class StrictForwardInsertionTests(unittest.TestCase):
    def test_appends_in_chronological_order(self):
        animated = Animated(Real).add_keyframe(0, 1).add_keyframe(2, 3)
        self.assertEqual([w.time for w in animated.waypoints], [0.0, 2.0])
        self.assertEqual(animated.at(1).data, 2.0)

    def test_earlier_insertion_is_rejected_without_mutation(self):
        animated = Animated(Real).add_keyframe(2, 20)
        original = list(animated.waypoints)
        with self.assertRaisesRegex(ValueError, "time must be incremental"):
            animated.add_keyframe(1, 10)
        self.assertEqual(animated.waypoints, original)
        self.assertIs(animated.waypoints[0], original[0])

    def test_same_time_merges_tail(self):
        animated = Animated(Real).add_keyframe(1, 10)
        original = animated.waypoints[0]
        animated.add_keyframe(1, 20)
        self.assertEqual(len(animated.waypoints), 1)
        self.assertIs(animated.waypoints[0], original)
        self.assertEqual(animated.at(1).data, 20.0)

    def test_to_start_appends_synthetic_hold_before_endpoint(self):
        animated = Animated(Real).add_keyframe(0, 5)
        animated.add_keyframe(3, 10, start=2)
        self.assertEqual([w.time for w in animated.waypoints], [0.0, 2.0, 3.0])
        self.assertEqual(animated.waypoints[1].value.data, 5.0)

    def test_to_start_before_tail_is_rejected_without_mutation(self):
        animated = Animated(Real).add_keyframe(0, 5).add_keyframe(4, 10)
        original = list(animated.waypoints)
        with self.assertRaisesRegex(ValueError, "start time must not precede"):
            animated.add_keyframe(5, 20, start=2)
        self.assertEqual(animated.waypoints, original)

    def test_hand_built_out_of_order_waypoints_are_rejected(self):
        animated = Animated(Real)
        later = Waypoint()
        later.time = 2
        later.value = Real(2)
        earlier = Waypoint()
        earlier.time = 1
        earlier.value = Real(1)
        animated.waypoints.append(later)
        with self.assertRaisesRegex(ValueError, "time must be incremental"):
            animated.waypoints.append(earlier)
        # A failed append leaves the chain untouched.
        self.assertEqual(list(animated.waypoints), [later])
        self.assertIsNone(later._prev)
        self.assertIsNone(later._next)
        self.assertIs(animated.waypoints.first, later)
        self.assertIs(animated.waypoints.last, later)


if __name__ == "__main__":
    unittest.main()
