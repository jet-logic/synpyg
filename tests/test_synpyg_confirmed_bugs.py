"""Regression tests for confirmed issues in the supplied Synpyg snapshot.

Place this file in the repository's ``tests/`` directory and run it from the
repository root with:

    python -m unittest -v tests.test_synpyg_confirmed_bugs

Tests for current bugs use ``@unittest.expectedFailure`` and assert the desired
behaviour. Once a fix lands, unittest reports an unexpected success; remove the
decorator for that test. The ordinary tests pin working behaviour.
"""

import unittest
from xml.etree import ElementTree as ET

from synpyg.animated import Animated
from synpyg.canvas import Canvas
from synpyg.layer import SolidColorLayer
from synpyg.ref import Ref
from synpyg.track.track import Track
from synpyg.valuenode import Add
from synpyg.value import Color, DynamicList, List, Matrix, Real
from synpyg.xmlio import parse_sif


class ValueNodeDefinitionValidationTests(unittest.TestCase):
    def test_exported_value_node_reference_to_unexported_id_is_rejected(self):
        """A ValueNode link must obey the same export rule as a waypoint Ref."""
        orphan = Real(1.0, id="orphan")
        exported_node = Add(Ref(orphan), Real(2.0))
        canvas = Canvas()
        canvas.export("sum", exported_node)

        with self.assertRaisesRegex(ValueError, "not exported"):
            canvas.check_defs()

    def test_exported_value_node_reference_cycles_are_rejected(self):
        """Cycles through ValueNode.links must be found before XML is written."""
        left = Add(Real(1.0), Real(2.0))
        right = Add(Real(3.0), Real(4.0))
        left.links["lhs"] = Ref(right)
        right.links["rhs"] = Ref(left)

        canvas = Canvas()
        canvas.export("left", left)
        canvas.export("right", right)

        with self.assertRaisesRegex(ValueError, "reference cycle"):
            canvas.check_defs()

    def test_nested_value_node_link_reference_to_unexported_id_is_rejected(self):
        """References are checked even inside a nested, unexported ValueNode."""
        orphan = Real(1.0, id="orphan")
        nested = Add(Ref(orphan), Real(2.0))
        exported_node = Add(nested, Real(3.0))
        canvas = Canvas()
        canvas.export("sum", exported_node)

        with self.assertRaisesRegex(ValueError, "not exported"):
            canvas.check_defs()

    def test_cycle_through_nested_value_node_link_is_rejected(self):
        """References in an embedded ValueNode contribute to the export graph."""
        nested = Add(Real(1.0), Real(2.0))
        left = Add(nested, Real(3.0))
        right = Add(Real(4.0), Real(5.0))
        nested.links["lhs"] = Ref(right)
        right.links["rhs"] = Ref(left)

        canvas = Canvas()
        canvas.export("left", left)
        canvas.export("right", right)

        with self.assertRaisesRegex(ValueError, "reference cycle"):
            canvas.check_defs()

    def test_exported_value_node_can_reference_another_export(self):
        """Valid ValueNode references remain accepted and serialize normally."""
        canvas = Canvas()
        base = canvas.export("base", Real(1.0))
        total = canvas.export("sum", Add(Ref(base), Real(2.0)))

        canvas.check_defs()
        root = canvas.to_xml_element(ET)

        self.assertIs(canvas.defs["sum"], total)
        self.assertEqual(root.find("defs/real").get("value"), "1")
        lhs = root.find("defs/add/lhs")
        self.assertEqual(lhs.get("use"), "base")
        self.assertEqual(len(lhs), 0)

    def test_external_string_reference_in_value_node_is_left_unresolved(self):
        """Plain use strings are external references, not local export targets."""
        canvas = Canvas()
        canvas.export("sum", Add(Ref("other.sif#value"), Real(2.0)))

        canvas.check_defs()
        root = canvas.to_xml_element(ET)

        self.assertEqual(
            root.find("defs/add/lhs").get("use"), "other.sif#value"
        )

    def test_unexported_reference_in_animated_waypoint_is_rejected(self):
        """The existing Animated waypoint reference validation still works."""
        orphan = Real(1.0, id="orphan")
        animated = Animated(Real).add_keyframe(0.0, Ref(orphan))
        canvas = Canvas()
        canvas.export("animated", animated)

        with self.assertRaisesRegex(ValueError, "not exported"):
            canvas.check_defs()


class AnimatedListInterpolationTests(unittest.TestCase):
    def test_animated_list_holds_left_value_until_right_keyframe(self):
        animated = Animated(List)
        animated.add_keyframe(0.0, List([Real(1.0)]))
        animated.add_keyframe(1.0, List([Real(2.0)]))

        self.assertEqual(tuple(item.data for item in animated.at(0.5).data), (1.0,))
        self.assertEqual(tuple(item.data for item in animated.at(1.0).data), (2.0,))

    def test_animated_dynamic_list_holds_left_value_until_right_keyframe(self):
        animated = Animated(DynamicList)
        animated.add_keyframe(
            0.0, DynamicList([Real(1.0)], type="real")
        )
        animated.add_keyframe(
            1.0, DynamicList([Real(2.0)], type="real")
        )

        self.assertEqual(animated.at(0.5).items[0].data, 1.0)
        self.assertEqual(animated.at(1.0).items[0].data, 2.0)
        self.assertEqual(animated.at(0.5).type, "real")
        self.assertEqual(animated.at(1.0).type, "real")

    def test_scalar_animation_still_interpolates_linearly(self):
        animated = Animated(Real, interpolation="linear")
        animated.add_keyframe(0.0, 2.0)
        animated.add_keyframe(2.0, 6.0)

        self.assertEqual(animated.at(1.0).data, 4.0)


class ParsedEmptyParameterTests(unittest.TestCase):
    def test_assigning_empty_known_parameter_replaces_preserved_placeholder(self):
        canvas = parse_sif(
            '<canvas version="1.2">'
            '<layer type="solid_color" version="0.1">'
            '<param name="color" guid="color-guid" />'
            '</layer>'
            '</canvas>'
        )
        layer = next(iter(canvas))
        layer.color = Color((1.0, 0.0, 0.0, 1.0))

        params = layer.to_xml_element(ET).findall("param[@name='color']")
        self.assertEqual(len(params), 1)
        self.assertEqual(params[0][0].tag, "color")
        self.assertEqual(params[0].get("guid"), "color-guid")

    def test_unassigned_empty_known_parameter_is_preserved_once(self):
        canvas = parse_sif(
            '<canvas version="1.2">'
            '<layer type="solid_color" version="0.1">'
            '<param name="color" />'
            '</layer>'
            '</canvas>'
        )
        layer = next(iter(canvas))

        params = layer.to_xml_element(ET).findall("param[@name='color']")
        self.assertEqual(len(params), 1)
        self.assertEqual(len(params[0]), 0)


class MatrixValidationTests(unittest.TestCase):
    def test_matrix_coerces_raw_nine_element_data(self):
        matrix = Matrix.coerce((1, 0, 0, 0, 1, 0, 0, 0, 1))

        self.assertIsInstance(matrix, Matrix)
        self.assertEqual(matrix.data, (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0))

    def test_matrix_rejects_boolean_and_non_finite_components(self):
        invalid_values = (True, float("nan"), float("inf"), -float("inf"))
        for invalid in invalid_values:
            with self.subTest(invalid=invalid):
                with self.assertRaises((TypeError, ValueError)):
                    Matrix((invalid, 0, 0, 0, 1, 0, 0, 0, 1))

    def test_matrix_accepts_a_finite_identity_matrix(self):
        matrix = Matrix((1, 0, 0, 0, 1, 0, 0, 0, 1))

        self.assertEqual(matrix.data, (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0))

    def test_matrix_coerces_nested_three_by_three_data(self):
        matrix = Matrix.coerce(((1, 0, 0), (0, 1, 0), (0, 0, 1)))

        self.assertEqual(matrix.data, (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0))


class TrackTimeValidationTests(unittest.TestCase):
    def test_track_rejects_boolean_clock_values(self):
        """Booleans are rejected as durations elsewhere in the track API."""
        with self.assertRaises((TypeError, ValueError)):
            Track(current_time=True)
        with self.assertRaises((TypeError, ValueError)):
            Track(hint_dur=True)
        with self.assertRaises((TypeError, ValueError)):
            Track().advance(True)

    def test_track_accepts_finite_non_negative_float_times(self):
        track = Track(current_time=1.25)
        track.advance(0.75)

        self.assertEqual(track.current_time, 2.0)


if __name__ == "__main__":
    unittest.main()
