from pathlib import Path

from tactmap.plan import validate
from tactmap.rules import Options, analyze

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
BOX = [[0, 0], [20, 0], [20, 14], [0, 14], [0, 0]]


def run(walls=None, routes=(), rooms=(), symbols=(), scale=10, title="Test", opts=None):
    data = {"title": title, "walls": walls if walls is not None else [BOX], "routes": list(routes),
            "rooms": list(rooms), "symbols": list(symbols)}
    if scale is not None:
        data["scale"] = scale
    plan, findings = validate(data)
    return analyze(plan, opts or Options(), findings)


def codes(res):
    return [f.code for f in res.findings]
