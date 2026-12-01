import unittest

from tactmap import geometry as g


class SegmentDistance(unittest.TestCase):
    def test_parallel(self):
        d, c1, c2 = g.segment_distance((0, 0), (10, 0), (5, 2), (15, 2))
        self.assertAlmostEqual(d, 2.0)
        self.assertAlmostEqual(c1[1], 0.0)
        self.assertAlmostEqual(c2[1], 2.0)

    def test_crossing(self):
        d, c1, _ = g.segment_distance((0, 0), (10, 10), (0, 10), (10, 0))
        self.assertAlmostEqual(d, 0.0)
        self.assertAlmostEqual(c1[0], 5.0)

    def test_touching_at_end(self):
        d, _, _ = g.segment_distance((0, 0), (10, 0), (10, 0), (10, 5))
        self.assertLessEqual(d, g.TOUCH)

    def test_skew(self):
        d, c1, c2 = g.segment_distance((0, 0), (10, 0), (12, 1), (20, 9))
        self.assertAlmostEqual(d, (4 + 1) ** 0.5)
        self.assertEqual(c1, (10.0, 0.0))
        self.assertEqual(c2, (12.0, 1.0))

    def test_point_like(self):
        d, _, _ = g.segment_distance((3, 4), (3, 4), (0, 0), (0, 0))
        self.assertAlmostEqual(d, 5.0)
        d, _, _ = g.segment_distance((5, 3), (5, 3), (0, 0), (10, 0))
        self.assertAlmostEqual(d, 3.0)


class TransformAndBoxes(unittest.TestCase):
    def test_transform(self):
        self.assertEqual(g.to_map((4, 10), (0, 0), 10, 10), (50, 110))
        self.assertEqual(g.to_map((2, 3), (1, -1), 5, 10), (15, 30))

    def test_fit_scale_rounds_down_to_half(self):
        # (280 - 20) / 17 = 15.29 -> 15.0; (215 - 20 - 11.65) / 9 = 20.37
        self.assertEqual(g.fit_scale(280, 215, 10, 17, 9, 11.65), 15.0)
        # (280 - 20) / 16 = 16.25 -> 16.0
        self.assertEqual(g.fit_scale(280, 215, 10, 16, 10, 11.65), 16.0)

    def test_box_segment_distance(self):
        box = (0, 0, 10, 5)
        self.assertAlmostEqual(g.box_segment_distance(box, (0, 8), (10, 8)), 3.0)
        self.assertEqual(g.box_segment_distance(box, (-5, 2), (15, 2)), 0.0)  # crosses
        self.assertEqual(g.box_segment_distance(box, (2, 2), (3, 3)), 0.0)  # inside
        self.assertAlmostEqual(g.box_segment_distance(box, (13, 9), (20, 9)), 5.0)


if __name__ == "__main__":
    unittest.main()
