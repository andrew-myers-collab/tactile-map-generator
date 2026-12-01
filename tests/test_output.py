import io
import json
import os
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tactmap import mesh
from tactmap.cli import demo, main, report_json, run_check
from tactmap.preview import preview_svg
from tactmap.rules import Options

from .helpers import SAMPLES


def center():
    return run_check(SAMPLES / "center.json", Options())


class MeshAndOutput(unittest.TestCase):
    def test_every_shell_watertight(self):
        res = center()
        shells = mesh.map_shells(res) + mesh.key_shells(res)
        self.assertGreater(len(shells), 100)
        for shell in shells:
            self.assertTrue(mesh.is_watertight(shell))

    def test_binary_stl_size(self):
        res = center()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "map.stl"
            n = mesh.write_stl(path, mesh.map_shells(res))
            self.assertEqual(path.stat().st_size, 84 + 50 * n)

    def test_notch_present(self):
        w, h = Options().plate
        verts = {(round(v[0], 6), round(v[1], 6)) for v in mesh.plate(w, h, 2.0)[0]}
        self.assertIn((mesh.NOTCH, h), verts)
        self.assertIn((0, h - mesh.NOTCH), verts)
        self.assertNotIn((0, h), verts)
        self.assertIn((w, h), verts)

    def test_preview_one_circle_per_dot(self):
        res = center()
        svg = preview_svg(res)
        self.assertEqual(svg.count("<circle"), len(mesh.map_dots(res)))
        self.assertGreater(svg.count("<circle"), 50)

    def test_report_json_parses(self):
        data = json.loads(report_json("center", center()))
        self.assertEqual(data["errors"], 0)
        self.assertEqual([f["code"] for f in data["findings"]], ["TAC004"])
        self.assertEqual(data["key"], [{"abbr": "sc", "label": "Storage Closet"}])

    def test_dot_cap_top_height(self):
        d = Options().dots
        verts, _ = mesh.dot_cap(5, 5, 2.0, d)
        self.assertAlmostEqual(max(v[2] for v in verts), 2.0 + d["height"])


class Cli(unittest.TestCase):
    def quiet(self, argv):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            try:
                code = main(argv)
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue()

    def test_exit_codes(self):
        self.assertEqual(self.quiet(["check", str(SAMPLES / "center.json")])[0], 0)
        self.assertEqual(self.quiet(["check", str(SAMPLES / "tight.json")])[0], 1)
        self.assertEqual(self.quiet(["check", "no-such-file.json"])[0], 2)
        self.assertEqual(self.quiet(["check", str(SAMPLES / "center.json"), "--min-gap", "9"])[0], 2)
        self.assertEqual(self.quiet(["check"])[0], 2)

    def test_build_writes_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _ = self.quiet(["build", str(SAMPLES / "center.json"), "-o", tmp])
            self.assertEqual(code, 0)
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()),
                             ["key.stl", "map.stl", "preview.svg", "report.txt"])
            code, _ = self.quiet(["build", str(SAMPLES / "simple.svg"), "-o", tmp + "/s"])
            self.assertEqual(sorted(p.name for p in Path(tmp, "s").iterdir()), ["map.stl", "preview.svg", "report.txt"])
            code, _ = self.quiet(["build", str(SAMPLES / "too_big.json"), "-o", tmp + "/b"])
            self.assertEqual(code, 1)
            self.assertFalse(Path(tmp, "b").exists())

    def test_import_svg_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "plan.json"
            code, _ = self.quiet(["import-svg", str(SAMPLES / "simple.svg"), "-o", str(out)])
            self.assertEqual(code, 0)
            self.assertEqual(self.quiet(["check", str(out)])[0], 0)

    def test_demo_summary(self):
        old = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)
            try:
                buf = io.StringIO()
                self.assertEqual(demo(buf), 0)
                text = buf.getvalue()
                for name in ("map.stl", "key.stl", "preview.svg"):
                    self.assertTrue(Path("demo-out/center", name).exists())
            finally:
                os.chdir(old)
        self.assertIn("center: scale 10.0 mm/m, plate 280 x 215 mm, 5 walls, 1 route, 5 symbols, "
                      "5 labels (1 in key), 0 errors, 1 warning\n", text)
        self.assertTrue(text.endswith("8 samples, 2 built, 6 with errors\n"))
        self.assertEqual(sorted(set(re.findall(r"TAC00\d", text))), [f"TAC00{i}" for i in range(1, 10)])


if __name__ == "__main__":
    unittest.main()
