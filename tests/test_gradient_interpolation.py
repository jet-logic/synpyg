import unittest

from synpyg.animated import Animated
from synpyg.value import Color, Gradient


class GradientInterpolationTests(unittest.TestCase):
    def test_matching_stops_interpolate_all_rgba_channels(self):
        start = Gradient([
            (0.0, (0.0, 0.0, 0.0, 0.2)),
            (1.0, (1.0, 0.0, 0.0, 1.0)),
        ])
        end = Gradient([
            (0.0, (1.0, 1.0, 1.0, 0.8)),
            (1.0, (0.0, 0.0, 1.0, 0.4)),
        ])

        middle = Gradient.as_kind().interpolate(start, end, 0.5)

        self.assertEqual([pos for pos, _ in middle.stops], [0.0, 1.0])
        self.assertEqual(middle.stops[0][1].data, (0.5, 0.5, 0.5, 0.5))
        self.assertEqual(middle.stops[1][1].data, (0.5, 0.0, 0.5, 0.7))

    def test_different_stop_positions_are_unioned_and_sampled(self):
        start = Gradient([
            (0.0, (0.0, 0.0, 0.0, 1.0)),
            (1.0, (1.0, 1.0, 1.0, 1.0)),
        ])
        end = Gradient([
            (0.0, (1.0, 0.0, 0.0, 1.0)),
            (0.5, (0.0, 1.0, 0.0, 1.0)),
            (1.0, (0.0, 0.0, 1.0, 1.0)),
        ])

        middle = start.interpolate(end, 0.5)

        self.assertEqual([pos for pos, _ in middle.stops], [0.0, 0.5, 1.0])
        self.assertEqual(middle.stops[0][1].data, (0.5, 0.0, 0.0, 1.0))
        self.assertEqual(middle.stops[1][1].data, (0.25, 0.75, 0.25, 1.0))
        self.assertEqual(middle.stops[2][1].data, (0.5, 0.5, 1.0, 1.0))

    def test_zero_and_one_amount_preserve_the_endpoint_gradients(self):
        start = Gradient([
            (0.0, (0.0, 0.0, 0.0, 1.0)),
            (1.0, (1.0, 1.0, 1.0, 1.0)),
        ])
        end = Gradient([
            (0.0, (1.0, 0.0, 0.0, 1.0)),
            (0.5, (0.0, 1.0, 0.0, 1.0)),
            (1.0, (0.0, 0.0, 1.0, 1.0)),
        ])

        at_start = start.interpolate(end, 0.0)
        at_end = start.interpolate(end, 1.0)

        self.assertEqual([pos for pos, _ in at_start.stops], [0.0, 0.5, 1.0])
        self.assertEqual(at_start.stops[1][1].data, (0.5, 0.5, 0.5, 1.0))
        self.assertEqual([pos for pos, _ in at_end.stops], [0.0, 0.5, 1.0])
        self.assertEqual(at_end.stops[1][1].data, (0.0, 1.0, 0.0, 1.0))

    def test_duplicate_positions_preserve_hard_color_transitions(self):
        start = Gradient([
            (0.0, (0.0, 0.0, 0.0, 1.0)),
            (0.5, (1.0, 0.0, 0.0, 1.0)),
            (0.5, (0.0, 0.0, 1.0, 1.0)),
            (1.0, (1.0, 1.0, 1.0, 1.0)),
        ])
        end = Gradient([
            (0.0, (0.0, 0.0, 0.0, 1.0)),
            (1.0, (0.0, 0.0, 0.0, 1.0)),
        ])

        middle = start.interpolate(end, 0.5)
        duplicate_stops = [stop for stop in middle.stops if stop[0] == 0.5]

        self.assertEqual(len(duplicate_stops), 2)
        self.assertEqual(duplicate_stops[0][1].data, (0.5, 0.0, 0.0, 1.0))
        self.assertEqual(duplicate_stops[1][1].data, (0.0, 0.0, 0.5, 1.0))

    def test_one_stop_gradient_is_treated_as_constant(self):
        constant = Gradient([(0.25, (1.0, 0.0, 0.0, 1.0))])
        ramp = Gradient([
            (0.0, (0.0, 0.0, 0.0, 0.0)),
            (1.0, (0.0, 0.0, 1.0, 1.0)),
        ])

        middle = constant.interpolate(ramp, 0.5)

        self.assertEqual([pos for pos, _ in middle.stops], [0.0, 1.0])
        self.assertEqual(middle.stops[0][1].data, (0.5, 0.0, 0.0, 0.5))
        self.assertEqual(middle.stops[1][1].data, (0.5, 0.0, 0.5, 1.0))

    def test_empty_gradient_interpolates_as_transparent_black(self):
        empty = Gradient()
        opaque_red = Gradient([
            (0.0, (1.0, 0.0, 0.0, 1.0)),
            (1.0, (1.0, 0.0, 0.0, 1.0)),
        ])

        middle = empty.interpolate(opaque_red, 0.25)

        self.assertEqual([pos for pos, _ in middle.stops], [0.0, 1.0])
        self.assertEqual(middle.stops[0][1].data, (0.25, 0.0, 0.0, 0.25))
        self.assertEqual(middle.stops[1][1].data, (0.25, 0.0, 0.0, 0.25))
        self.assertEqual(empty.interpolate(Gradient(), 0.5).stops, ())

    def test_animated_gradient_uses_the_composite_interpolator(self):
        start = Gradient([
            (0.0, (0.0, 0.0, 0.0, 1.0)),
            (1.0, (1.0, 1.0, 1.0, 1.0)),
        ])
        end = Gradient([
            (0.0, (1.0, 0.0, 0.0, 1.0)),
            (0.5, (0.0, 1.0, 0.0, 1.0)),
            (1.0, (0.0, 0.0, 1.0, 1.0)),
        ])
        animated = Animated(Gradient)
        animated.add_keyframe(0.0, start, after="linear")
        animated.add_keyframe(1.0, end, before="linear")

        middle = animated.at(0.5)

        self.assertEqual([pos for pos, _ in middle.stops], [0.0, 0.5, 1.0])
        self.assertEqual(middle.stops[1][1].data, (0.25, 0.75, 0.25, 1.0))

    def test_interpolation_extrapolates_like_other_value_kinds(self):
        start = Gradient([(0.0, (0.0, 0.0, 0.0, 1.0))])
        end = Gradient([(0.0, (1.0, 0.5, 0.0, 1.0))])

        extrapolated = start.interpolate(end, 1.5)

        self.assertEqual(extrapolated.stops[0][1].data, (1.5, 0.75, 0.0, 1.0))

    def test_invalid_amount_is_rejected(self):
        gradient = Gradient([(0.0, (1.0, 0.0, 0.0, 1.0))])
        for amount in (True, float("nan"), float("inf"), "half"):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                gradient.interpolate(gradient, amount)

    def test_result_has_no_source_xml_identity(self):
        start = Gradient(
            [(0.0, Color((1, 0, 0, 1), id="start-color"))],
            id="start-gradient",
        )
        end = Gradient(
            [(0.0, Color((0, 0, 1, 1), id="end-color"))],
            id="end-gradient",
        )

        result = start.interpolate(end, 0.5)

        self.assertNotIn("id", result.__dict__)
        self.assertNotIn("id", result.stops[0][1].__dict__)


if __name__ == "__main__":
    unittest.main()
