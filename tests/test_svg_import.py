import unittest

from tactmap.plan import import_svg, load

from .helpers import SAMPLES

NS = 'xmlns="http://www.w3.org/2000/svg"'


class SvgImport(unittest.TestCase):
    def test_each_element_type(self):
        data, findings = import_svg(
            f'<svg {NS}><title>T</title><line x1="0" y1="0" x2="100" y2="0"/>'
            '<polyline points="0,0 50,50" class="route"/><polygon points="0,0 10,0 10,10"/>'
            '<rect x="0" y="0" width="200" height="100"/><text x="20" y="30" data-abbr="ab">Ab</text></svg>')
        self.assertEqual(findings, [])
        self.assertEqual(data["title"], "T")
        self.assertEqual(len(data["walls"]), 3)
        self.assertEqual(len(data["routes"]), 1)
        self.assertEqual(len(data["walls"][1]), 4)  # polygon closed
        self.assertEqual(len(data["walls"][2]), 5)  # rect closed
        self.assertEqual(data["rooms"], [{"label": "Ab", "at": [0.2, 0.7], "abbr": "ab"}])

    def test_units_per_meter_and_y_flip(self):
        data, _ = import_svg(f'<svg {NS}><line x1="0" y1="0" x2="200" y2="400"/></svg>', units_per_m=200)
        self.assertEqual(data["walls"][0], [[0.0, 2.0], [1.0, 0.0]])

    def test_transform_rejected(self):
        plan, findings = load(SAMPLES / "transform.svg")
        self.assertIn("TAC007", [f.code for f in findings])
        self.assertIn("transform", findings[0].message)

    def test_unknown_element_skipped(self):
        data, findings = import_svg(f'<svg {NS}><circle r="5"/><line x1="0" y1="0" x2="9" y2="0"/></svg>')
        self.assertEqual([f.code for f in findings], ["TAC008"])
        self.assertEqual(len(data["walls"]), 1)


if __name__ == "__main__":
    unittest.main()
