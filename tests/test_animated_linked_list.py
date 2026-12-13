import unittest
from xml.etree import ElementTree as ET

from synpyg.animated import Animated, Waypoint
from synpyg.value import Real


class DoublyLinkedWaypointTests(unittest.TestCase):
    def test_first_last_and_bidirectional_links(self):
        animated = Animated(Real)
        self.assertIsNone(animated.waypoints.first)
        self.assertIsNone(animated.waypoints.last)
        self.assertEqual(len(animated.waypoints), 0)

        animated.add_keyframe(0, 0).add_keyframe(1, 10).add_keyframe(2, 20)
        first, middle, last = animated.waypoints

        self.assertIsNone(first._prev)
        self.assertIs(first._next, middle)
        self.assertIs(middle._prev, first)
        self.assertIs(middle._next, last)
        self.assertIs(last._prev, middle)
        self.assertIsNone(last._next)
        self.assertIs(animated.waypoints.first, first)
        self.assertIs(animated.waypoints.last, last)

    def test_forward_and_backward_iteration(self):
        animated = Animated(Real)
        animated.add_keyframe(0, 0).add_keyframe(1, 10).add_keyframe(2, 20)
        points = list(animated.waypoints)

        self.assertEqual(list(reversed(animated.waypoints)), list(reversed(points)))
        self.assertIs(animated.waypoints[0], points[0])
        self.assertIs(animated.waypoints[-1], points[-1])
        self.assertEqual(animated.waypoints[1:], points[1:])

    def test_tail_merge_keeps_existing_node_and_links(self):
        animated = Animated(Real)
        animated.add_keyframe(0, 0).add_keyframe(1, 10)
        first, tail = animated.waypoints

        animated.add_keyframe(1, 15)

        self.assertEqual(len(animated.waypoints), 2)
        self.assertIs(animated.waypoints.last, tail)
        self.assertIs(first._next, tail)
        self.assertIs(tail._prev, first)
        self.assertIsNone(tail._next)
        self.assertEqual(tail.value.data, 15.0)

    def test_append_rejects_earlier_time_without_changing_links(self):
        animated = Animated(Real).add_keyframe(2, 20)
        tail = animated.waypoints.last
        earlier = Waypoint()._assign(time=1)
        earlier.value = Real(10)

        with self.assertRaisesRegex(ValueError, "time must be incremental"):
            animated.waypoints.append(earlier)

        self.assertEqual(len(animated.waypoints), 1)
        self.assertIs(animated.waypoints.first, tail)
        self.assertIs(animated.waypoints.last, tail)
        self.assertIsNone(tail._prev)
        self.assertIsNone(tail._next)
        self.assertIsNone(earlier._owner)

    def test_waypoint_cannot_be_linked_into_two_animations(self):
        first = Animated(Real)
        second = Animated(Real)
        waypoint = Waypoint()._assign(time=0)
        waypoint.value = Real(1)

        first.waypoints.append(waypoint)
        with self.assertRaisesRegex(ValueError, "more than one animation"):
            second.waypoints.append(waypoint)

        self.assertIs(first.waypoints.first, waypoint)
        self.assertIsNone(second.waypoints.first)

    def test_extend_rejects_duplicate_nodes_without_partial_linking(self):
        animated = Animated(Real).add_keyframe(0, 0)
        existing = animated.waypoints.last
        duplicate = Waypoint()._assign(time=1)
        duplicate.value = Real(1)

        with self.assertRaisesRegex(ValueError, "appear twice"):
            animated.waypoints.extend([duplicate, duplicate])

        self.assertEqual(len(animated.waypoints), 1)
        self.assertIs(animated.waypoints.last, existing)
        self.assertIsNone(duplicate._owner)

    def test_extend_rejects_out_of_order_batch_without_partial_linking(self):
        animated = Animated(Real)
        later = Waypoint()._assign(time=2)
        earlier = Waypoint()._assign(time=1)
        later.value = Real(2)
        earlier.value = Real(1)

        with self.assertRaisesRegex(ValueError, "time must be incremental"):
            animated.waypoints.extend([later, earlier])

        self.assertEqual(len(animated.waypoints), 0)
        self.assertIsNone(animated.waypoints.first)
        self.assertIsNone(animated.waypoints.last)
        self.assertIsNone(later._owner)
        self.assertIsNone(earlier._owner)

    def test_full_slice_replacement_restores_chain_and_detaches_new_nodes(self):
        animated = Animated(Real).add_keyframe(0, 0).add_keyframe(1, 10)
        original_chain = animated.waypoints
        original = tuple(original_chain)
        new_waypoint = Waypoint()._assign(time=2)
        new_waypoint.value = Real(20)
        original_states = tuple((wp, wp.__dict__.copy()) for wp in original)

        original[-1].value = Real(99)
        original_chain.append(new_waypoint)
        original_chain[:] = original
        for waypoint, attributes in original_states:
            waypoint.__dict__.clear()
            waypoint.__dict__.update(attributes)

        self.assertIs(animated.waypoints, original_chain)
        self.assertEqual(tuple(animated.waypoints), original)
        self.assertEqual(animated.waypoints[-1].value.data, 10.0)
        self.assertIsNone(new_waypoint._owner)
        self.assertIsNone(new_waypoint._prev)
        self.assertIsNone(new_waypoint._next)
        self.assertIs(original[0]._next, original[1])
        self.assertIs(original[1]._prev, original[0])

    def test_existing_start_time_before_tail_does_not_add_a_hold(self):
        animated = Animated(Real).add_keyframe(0, 5).add_keyframe(2, 10)

        animated.add_keyframe(3, 20, start=0)

        self.assertEqual([point.time for point in animated.waypoints], [0, 2, 3])

    def test_xml_serializes_in_forward_link_order(self):
        animated = Animated(Real).add_keyframe(0, 0).add_keyframe(1, 10).add_keyframe(2, 20)
        root = animated.to_xml_element(ET)
        self.assertEqual([node.get("time") for node in root], ["0s", "1s", "2s"])

    def test_evaluation_uses_neighbors_from_links(self):
        animated = Animated(Real, interpolation="linear")
        animated.add_keyframe(0, 0).add_keyframe(1, 10).add_keyframe(2, 20)
        self.assertEqual(animated.at(0.5).data, 5.0)
        self.assertEqual(animated.at(1.5).data, 15.0)


if __name__ == "__main__":
    unittest.main()
