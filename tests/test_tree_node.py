import copy
import pickle
import unittest

from synpyg.base import Base
from synpyg.canvas import Canvas
from synpyg.layer import CircleLayer
from synpyg.tree.linked3 import Node


class TreeNodeIntegrationTests(unittest.TestCase):
    def test_base_uses_the_current_tree_node(self):
        self.assertIs(Base.__mro__[1], Node)
        self.assertTrue(hasattr(Node, "prepend_child"))
        self.assertTrue(hasattr(Node, "insert_after"))

    def test_before_none_appends_and_reference_inserts(self):
        canvas = Canvas()
        first = canvas.add_circle_layer("first")
        last = canvas.add_circle_layer("last", before=None)
        middle = canvas.add_circle_layer("middle", before=last)
        self.assertEqual(list(canvas), [first, middle, last])

    def test_group_before_none_appends_to_its_canvas(self):
        group = Canvas().add_group_layer()
        a = group.add_circle_layer("a")
        b = group.add_circle_layer("b")
        self.assertEqual(list(group), [a, b])
        self.assertIs(a._parent, group.canvas.value)

    def test_group_forwards_new_mutators_to_its_canvas(self):
        group = Canvas().add_group_layer()
        a = group.add_circle_layer("a")
        b = group.add_circle_layer("b")

        first = CircleLayer("first")
        group.prepend_child(first)
        self.assertEqual(list(group), [first, a, b])

        after_a = CircleLayer("after_a")
        group.insert_after(a, after_a)
        self.assertEqual(list(group), [first, a, after_a, b])

        new = CircleLayer("new")
        group.replace_child(new, after_a)
        self.assertEqual(list(group), [first, a, new, b])

        group.remove_child(first)
        self.assertEqual(list(group), [a, new, b])
        self.assertIsNone(first._parent)
        self.assertIs(group._next, group._tail)  # nothing on its own chain

    def _nested(self):
        group = Canvas().add_group_layer("outer")
        group.add_circle_layer("a")
        inner = group.add_group_layer("inner")
        inner.add_circle_layer("deep")
        return group

    def _assert_clean_copy(self, original, clone):
        self.assertIsNot(clone, original)
        self.assertEqual([x.desc for x in clone], [x.desc for x in original])
        canvas = clone.canvas.value
        for layer in clone:
            self.assertIs(layer._parent, canvas)
        for new, old in zip(clone, original):
            self.assertIsNot(new, old)
        self.assertIs(clone._next, clone._tail)  # no stray siblings
        self.assertIsNone(clone._parent)

    def test_deepcopy_of_group_is_detached_and_consistent(self):
        group = self._nested()
        self._assert_clean_copy(group, copy.deepcopy(group))

    def test_pickle_round_trip_of_group(self):
        group = self._nested()
        self._assert_clean_copy(group, pickle.loads(pickle.dumps(group)))

    def test_deepcopy_of_canvas_keeps_layer_order_and_parent(self):
        canvas = Canvas()
        for name in "abc":
            canvas.add_circle_layer(name)
        clone = copy.deepcopy(canvas)
        self.assertEqual([x.desc for x in clone], ["a", "b", "c"])
        self.assertTrue(all(x._parent is clone for x in clone))

    def test_inserting_before_a_reference_is_not_linear(self):
        # _require_child must stay O(1) (see 0002); 3000 inserts finish fast.
        import time

        canvas = Canvas()
        for i in range(3000):
            canvas.add_circle_layer(str(i))
        anchor = canvas.last_child()
        start = time.perf_counter()
        for _ in range(1500):
            canvas.add_circle_layer(before=anchor)
        self.assertLess(time.perf_counter() - start, 1.0)


if __name__ == "__main__":
    unittest.main()
