"""Command line: check, build, import-svg, demo."""
import argparse
import json
import sys
from pathlib import Path

from . import mesh
from .braille import PRESETS
from .plan import load, import_svg
from .preview import preview_svg
from .rules import Options, analyze

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


class UsageError(Exception):
    pass


def _plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def summary(name, res):
    """One line per plan, as in the demo."""
    tail = f"{_plural(res.errors, 'error')}, {_plural(res.warnings, 'warning')}"
    if res.scale is None or res.plan is None:
        return f"{name}: input not usable, {tail}"
    p, (w, h) = res.plan, res.opts.plate
    return (f"{name}: scale {res.scale:.1f} mm/m, plate {w:g} x {h:g} mm, {_plural(len(p['walls']), 'wall')}, "
            f"{_plural(len(p['routes']), 'route')}, {_plural(len(p['symbols']), 'symbol')}, "
            f"{_plural(len(p['rooms']), 'label')} ({len(res.key)} in key), {tail}")


def report_text(name, res):
    lines = [summary(name, res)] + [f.text() for f in res.findings]
    if res.key:
        lines += ["Key:"] + [f"  {a} = {label}" for a, label in res.key]
    return "\n".join(lines) + "\n"


def report_json(name, res):
    return json.dumps({"plan": name, "scale": res.scale, "plate": list(res.opts.plate),
                       "errors": res.errors, "warnings": res.warnings,
                       "key": [{"abbr": a, "label": label} for a, label in res.key],
                       "findings": [f.to_dict() for f in res.findings]}, indent=2)


def run_check(path, opts, units_per_m=100.0):
    plan, findings = load(path, units_per_m)
    return analyze(plan, opts, findings)


def write_outputs(res, name, out):
    """Write map.stl, key.stl (when the key has entries), preview.svg, report.txt."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    mesh.write_stl(out / "map.stl", mesh.map_shells(res))
    if res.key:
        mesh.write_stl(out / "key.stl", mesh.key_shells(res))
    (out / "preview.svg").write_text(preview_svg(res), encoding="utf-8")
    (out / "report.txt").write_text(report_text(name, res), encoding="utf-8")


def _options(a):
    if a.preset not in PRESETS:
        raise UsageError(f"unknown preset {a.preset!r}; use one of {', '.join(PRESETS)}")
    try:
        w, h = (float(v) for v in a.plate.lower().split("x"))
    except ValueError:
        raise UsageError(f"--plate must look like 280x215, not {a.plate!r}") from None
    if not (50 <= w <= 1000 and 50 <= h <= 1000):
        raise UsageError("--plate sides must be 50 to 1000 mm")
    if a.scale is not None and not 2 <= a.scale <= 50:
        raise UsageError("--scale must be 2 to 50 mm per m")
    if not 2.0 <= a.min_gap <= 6.0:
        raise UsageError("--min-gap must be 2.0 to 6.0 mm")
    return Options(a.preset, (w, h), a.scale, a.min_gap)


def demo(stream):
    built = failed = 0
    samples = sorted(p for p in SAMPLES.iterdir() if p.suffix in (".json", ".svg"))
    for path in samples:
        res = run_check(path, Options())
        stream.write(summary(path.stem, res) + "\n")
        if res.errors:
            failed += 1
            for f in res.findings:
                stream.write("    " + f.text() + "\n")
        else:
            write_outputs(res, path.stem, Path("demo-out") / path.stem)
            built += 1
    stream.write(f"{len(samples)} samples, {built} built, {failed} with errors\n")
    return 0


def parser():
    ap = argparse.ArgumentParser(prog="tactmap", description="Raised-line tactile maps from simple floor plans.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "build"):
        sp = sub.add_parser(name)
        sp.add_argument("plan")
        if name == "build":
            sp.add_argument("-o", dest="out", required=True)
        sp.add_argument("--preset", default="ada-2010")
        sp.add_argument("--plate", default="280x215")
        sp.add_argument("--scale", type=float)
        sp.add_argument("--min-gap", type=float, default=3.0)
        sp.add_argument("--format", choices=("text", "json"), default="text")
    sp = sub.add_parser("import-svg")
    sp.add_argument("svg")
    sp.add_argument("-o", dest="out", required=True)
    sp.add_argument("--units-per-m", type=float, default=100.0)
    sub.add_parser("demo")
    return ap


def main(argv=None):
    a = parser().parse_args(argv)  # argparse exits 2 on usage errors
    try:
        if a.cmd == "demo":
            return demo(sys.stdout)
        if a.cmd == "import-svg":
            if a.units_per_m <= 0:
                raise UsageError("--units-per-m must be above 0")
            data, findings = import_svg(Path(a.svg).read_text(encoding="utf-8"), a.units_per_m)
            for f in findings:
                print(f.text())
            if data is None or any(f.severity == "error" for f in findings):
                return 1
            Path(a.out).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
            print(f"wrote {a.out}: {len(data['walls'])} walls, {len(data['routes'])} routes, {len(data['rooms'])} rooms")
            return 0
        if Path(a.plan).suffix.lower() not in (".json", ".svg"):
            raise UsageError("PLAN must be a .json or .svg file")
        opts = _options(a)
        res = run_check(a.plan, opts)
        name = Path(a.plan).stem
        print(report_json(name, res) if a.format == "json" else report_text(name, res), end="")
        if a.cmd == "build" and not res.errors:
            write_outputs(res, name, a.out)
            if a.format == "text":
                print(f"built {a.out}")
        return 1 if res.errors else 0
    except UsageError as exc:
        print(f"tactmap: error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"tactmap: error: cannot read or write: {exc}", file=sys.stderr)
        return 2
