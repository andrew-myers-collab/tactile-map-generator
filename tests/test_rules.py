import unittest

from tactmap.plan import import_svg, validate
from tactmap.rules import Options, analyze

from .helpers import BOX, codes, run


class Rules(unittest.TestCase):
    def test_tac001_given_scale_too_big(self):
        res = run(scale=50)
        self.assertEqual(codes(res), ["TAC001"])
        self.assertIn("plate is 280 x 215 mm", res.findings[0].text())

    def test_tac002_close_parallel_walls(self):
        res = run(walls=[BOX, [[2, 2], [8, 2]], [[2, 2.15], [8, 2.15]]])
        self.assertEqual(codes(res), ["TAC002"])
        self.assertEqual(res.findings[0].text(),
                         "TAC002 error: lines 1.5 mm apart (need 3.0) near (30.0, 30.8) mm on the map")

    def test_tac002_wall_and_route(self):
        res = run(routes=[[[2, 0.2], [10, 0.2]]])
        self.assertIn("TAC002", codes(res))

    def test_tac003_short_segment(self):
        res = run(walls=[BOX, [[5, 5], [5, 5.2]]])
        self.assertEqual(codes(res), ["TAC003"])
        self.assertEqual(res.findings[0].severity, "warning")

    def test_tac004_abbreviation_used(self):
        walls = [BOX, [[14, 10], [20, 10]], [[14, 10], [14, 14]]]
        res = run(walls=walls, rooms=[{"label": "Storage Closet", "at": [17, 12], "abbr": "sc"}])
        self.assertEqual(codes(res), ["TAC004"])
        self.assertEqual(res.key, [("sc", "Storage Closet")])

    def test_tac005_no_fit(self):
        walls = [BOX, [[18, 12.5], [20, 12.5]], [[18, 12.5], [18, 14]]]
        res = run(walls=walls, rooms=[{"label": "Storage Closet", "at": [19, 13.25], "abbr": "stc"}])
        self.assertEqual(codes(res), ["TAC005"])

    def test_tac005_missing_abbr(self):
        walls = [BOX, [[14, 10], [20, 10]], [[14, 10], [14, 14]]]
        res = run(walls=walls, rooms=[{"label": "Storage Closet", "at": [17, 12]}])
        self.assertEqual(codes(res), ["TAC005"])
        self.assertIn("has no abbr", res.findings[0].message)

    def test_tac006_symbol_near_wall_and_symbol(self):
        res = run(symbols=[{"type": "stairs", "at": [0.3, 5]}])
        self.assertEqual(codes(res), ["TAC006"])
        res = run(symbols=[{"type": "stairs", "at": [5, 5]}, {"type": "elevator", "at": [5.5, 5]}])
        self.assertEqual(codes(res), ["TAC006"])

    def test_tac007_input_errors(self):
        plan, findings = validate({"walls": [BOX, [[1, 1]]], "symbols": [{"type": "lift", "at": [1, 1]}],
                                   "rooms": [{"label": "A@", "at": [1, 1]}, {"label": " ", "at": [2, 2]}]})
        self.assertEqual([f.code for f in findings], ["TAC007"] * 4)
        self.assertEqual(validate([1, 2])[1][0].code, "TAC007")
        self.assertEqual(validate({"walls": [BOX], "scale": 80})[1][0].code, "TAC007")

    def test_tac008_unsupported_svg_element(self):
        _, findings = import_svg('<svg xmlns="http://www.w3.org/2000/svg"><rect width="5" height="5"/>'
                                 '<ellipse rx="1" ry="1"/></svg>')
        self.assertEqual([f.code for f in findings], ["TAC008"])
        self.assertIn("<ellipse>", findings[0].message)

    def test_tac009_clutter(self):
        syms = [{"type": "stairs", "at": [1.5 + 1.5 * (i % 6), 2 + 3 * (i // 6)]} for i in range(11)]
        res = run(symbols=syms)
        self.assertEqual(codes(res), ["TAC009"])

    def test_adjacent_segments_not_flagged(self):
        # A sharp zigzag: adjacent segments meet at a joint and must not count as close lines.
        res = run(walls=[BOX, [[5, 5], [10, 5.1], [5, 5.2]]])
        self.assertNotIn("TAC002", codes(res))

    def test_touching_walls_not_flagged(self):
        res = run(walls=[BOX, [[8, 0], [8, 6]], [[8, 6], [14, 6]], [[3, 3], [6, 3]], [[6, 3], [6, 8]]])
        self.assertEqual(codes(res), [])

    def test_clean_plan_has_no_findings(self):
        res = run(rooms=[{"label": "Lobby", "at": [10, 7]}], symbols=[{"type": "entrance", "at": [3, 3]}])
        self.assertEqual(codes(res), [])
        self.assertEqual(res.errors, 0)

    def test_options_override_scale(self):
        plan, _ = validate({"walls": [BOX], "scale": 10})
        res = analyze(plan, Options(scale=5))
        self.assertEqual(res.scale, 5)


if __name__ == "__main__":
    unittest.main()
