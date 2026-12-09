import unittest
from xml.etree import ElementTree as ET

from synpyg.animated import Animated, Waypoint
from synpyg.track.action import To
from synpyg.track.track import Track
from synpyg.ref import Ref
from synpyg.valuenode import Add
from synpyg.value import List, Real


class SyntheticHoldIdentityTests(unittest.TestCase):
    def test_hold_clones_value_and_drops_duplicate_identity(self):
        animated = Animated(Real)
        original = Real(1.0, id="source-value", guid="source-guid")
        animated.add_keyframe(0.0, original)

        track = Track()
        track.advance(2.0)
        track << To(animated, 5.0, dur=1.0)

        hold = next(w for w in animated.waypoints if w.time == 2.0)
        endpoint = next(w for w in animated.waypoints if w.time == 3.0)
        self.assertIsNot(hold.value, original)
        self.assertIsNot(hold.value, endpoint.value)
        self.assertEqual(hold.value.data, original.data)
        self.assertNotIn("id", hold.value.__dict__)
        self.assertNotIn("guid", hold.value.__dict__)
        self.assertEqual(original.id, "source-value")
        self.assertEqual(original.guid, "source-guid")

        root = animated.to_xml_element(ET)
        ids = [node.get("id") for node in root.iter() if node.get("id")]
        guids = [node.get("guid") for node in root.iter() if node.get("guid")]
        self.assertEqual(ids, ["source-value"])
        self.assertEqual(guids, ["source-guid"])

    def test_hold_clone_preserves_nested_reference_targets(self):
        target = Real(10.0, id="external-target")
        reference = Ref(target)
        node = Add(
            Real(1.0, id="nested-child"),
            reference,
            id="node-id",
            guid="node-guid",
        )
        animated = Animated(Real).add_keyframe(0.0, node)

        track = Track()
        track.advance(2.0)
        track << To(animated, 5.0, dur=1.0)

        hold = next(w for w in animated.waypoints if w.time == 2.0)
        self.assertIsNot(hold.value, node)
        self.assertNotIn("id", hold.value.__dict__)
        self.assertNotIn("guid", hold.value.__dict__)
        self.assertIs(hold.value.links["rhs"], reference)
        self.assertIs(hold.value.links["rhs"].target, target)
        self.assertNotIn("id", hold.value.links["lhs"].__dict__)

        xml = ET.tostring(animated.to_xml_element(ET), encoding="unicode")
        self.assertIn('use="external-target"', xml)

    def test_hold_clone_clears_identity_from_nested_value_tree(self):
        nested = Real(1.0, id="nested-id", guid="nested-guid")
        value = List([nested], id="list-id", guid="list-guid")
        animated = Animated(List).add_keyframe(0.0, value)

        track = Track()
        track.advance(2.0)
        track << To(animated, List([Real(2.0)]), dur=1.0)

        hold = next(w for w in animated.waypoints if w.time == 2.0)
        cloned_child = hold.value.data[0]
        self.assertIsNot(hold.value, value)
        self.assertIsNot(cloned_child, nested)
        self.assertEqual(cloned_child.data, nested.data)
        self.assertNotIn("id", hold.value.__dict__)
        self.assertNotIn("guid", hold.value.__dict__)
        self.assertNotIn("id", cloned_child.__dict__)
        self.assertNotIn("guid", cloned_child.__dict__)


class MissingWaypointTimeTests(unittest.TestCase):
    def make_malformed_animation(self):
        animated = Animated(Real)
        waypoint = Waypoint()
        waypoint.value = Real(1.0)
        animated.waypoints.append(waypoint)
        return animated

    def test_xml_serialization_validates_time_before_sorting(self):
        animated = self.make_malformed_animation()
        with self.assertRaisesRegex(ValueError, "Waypoint has no time"):
            animated.to_xml_element(ET)

    def test_evaluation_validates_time_before_sorting(self):
        animated = self.make_malformed_animation()
        with self.assertRaisesRegex(ValueError, "Waypoint has no time"):
            animated.at(0.0)


if __name__ == "__main__":
    unittest.main()
