import unittest

from tactmap.rules import MARGIN, label_size

from .helpers import BOX, run


def center(box):
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


class Placement(unittest.TestCase):
    def test_center_fit(self):
        res = run(rooms=[{"label": "Lobby", "at": [10, 7]}])
        _, text, cells, raw = res.labels[0]
        self.assertEqual(text, "Lobby")
        self.assertEqual(center(raw), (110.0, 80.0))
        self.assertAlmostEqual(raw[2] - raw[0], label_size(len(cells), res.opts.dots)[0])

    def test_offset_fit(self):
        # A wall just below the anchor blocks the centered box; the north offset fits.
        res = run(walls=[BOX, [[2, 6.8], [18, 6.8]]], rooms=[{"label": "Lobby", "at": [10, 7]}])
        raw = res.labels[0][3]
        self.assertAlmostEqual(center(raw)[0], 110.0)
        self.assertGreater(center(raw)[1], 80.0)

    def test_abbreviation_path(self):
        walls = [BOX, [[14, 10], [20, 10]], [[14, 10], [14, 14]]]
        res = run(walls=walls, rooms=[{"label": "Storage Closet", "at": [17, 12], "abbr": "sc"}])
        self.assertEqual(res.labels[0][1], "sc")
        self.assertEqual(len(res.key), 1)

    def test_failure_path(self):
        walls = [BOX, [[18, 12.5], [20, 12.5]], [[18, 12.5], [18, 14]]]
        res = run(walls=walls, rooms=[{"label": "Storage Closet", "at": [19, 13.25], "abbr": "stc"}])
        self.assertEqual(res.labels, [])
        self.assertEqual(res.key, [])

    def test_input_order(self):
        # The first room keeps its centered box; the second moves to an offset.
        rooms = [{"label": "Alpha", "at": [10, 7]}, {"label": "Beta", "at": [10, 7.6]}]
        res = run(rooms=rooms)
        self.assertEqual([r[1] for r in res.labels], ["Alpha", "Beta"])
        self.assertEqual(center(res.labels[0][3]), (110.0, 80.0))
        self.assertNotAlmostEqual(center(res.labels[1][3])[1], 86.0)
        res = run(rooms=rooms[::-1])
        self.assertAlmostEqual(center(res.labels[0][3])[1], 86.0)  # Beta first: centered

    def test_plate_margin(self):
        # Anchor near the left plate edge: the centered box leaves the margin, so the east offset wins.
        res = run(walls=[[[0, 0], [20, 0]]], rooms=[{"label": "Lobby", "at": [0.2, 10]}])
        raw = res.labels[0][3]
        self.assertGreaterEqual(raw[0] - res.opts.min_gap, MARGIN)
        self.assertGreater(center(raw)[0], 12.0)


if __name__ == "__main__":
    unittest.main()
