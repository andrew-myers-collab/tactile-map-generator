"""Plan input: findings, JSON validation, and the SVG subset import."""
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from .braille import BrailleError, translate

SYMBOL_TYPES = ("you_are_here", "entrance", "stairs", "elevator", "restroom")
SEVERITY = {"TAC001": "error", "TAC002": "error", "TAC003": "warning", "TAC004": "warning",
            "TAC005": "error", "TAC006": "error", "TAC007": "error", "TAC008": "warning",
            "TAC009": "warning"}


@dataclass
class Finding:
    code: str
    message: str
    at: tuple = None  # map point in mm, when the finding has a place

    @property
    def severity(self):
        return SEVERITY[self.code]

    def text(self):
        where = f" near ({self.at[0]:.1f}, {self.at[1]:.1f}) mm on the map" if self.at else ""
        return f"{self.code} {self.severity}: {self.message}{where}"

    def to_dict(self):
        return {"code": self.code, "severity": self.severity, "message": self.message,
                "at": [round(v, 2) for v in self.at] if self.at else None}


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _point(v):
    if isinstance(v, (list, tuple)) and len(v) == 2 and all(_is_num(c) for c in v):
        return (float(v[0]), float(v[1]))
    return None


def _text_ok(text, where, findings):
    try:
        translate(text)
        return True
    except BrailleError as exc:
        findings.append(Finding("TAC007", f"{where}: {exc}"))
        return False


def _polylines(data, key, findings):
    out = []
    items = data.get(key, [])
    if not isinstance(items, list):
        findings.append(Finding("TAC007", f"'{key}' must be a list of polylines"))
        return out
    for n, line in enumerate(items, 1):
        pts = [_point(p) for p in line] if isinstance(line, list) else [None]
        if None in pts:
            findings.append(Finding("TAC007", f"{key[:-1]} {n} has a point that is not [x, y]"))
        elif len(pts) < 2:
            findings.append(Finding("TAC007", f"{key[:-1]} {n} has {len(pts)} point (need 2 or more)"))
        else:
            out.append(pts)
    return out


def validate(data):
    """Check the plan shape. Returns (plan, findings); bad parts are dropped from the plan."""
    findings = []
    if not isinstance(data, dict):
        return None, [Finding("TAC007", "plan must be a JSON object")]
    plan = {"title": "", "scale": None, "walls": [], "routes": [], "rooms": [], "symbols": []}
    title = data.get("title", "")
    if not isinstance(title, str):
        findings.append(Finding("TAC007", "title must be text"))
    elif title.strip() and _text_ok(title, "title", findings):
        plan["title"] = title.strip()
    scale = data.get("scale")
    if scale is not None:
        if _is_num(scale) and 2 <= scale <= 50:
            plan["scale"] = float(scale)
        else:
            findings.append(Finding("TAC007", f"scale {scale!r} is not a number from 2 to 50"))
    plan["walls"] = _polylines(data, "walls", findings)
    plan["routes"] = _polylines(data, "routes", findings)
    if not plan["walls"] and not any(f.message.startswith("wall") for f in findings):
        findings.append(Finding("TAC007", "plan has no walls"))
    for n, room in enumerate(data.get("rooms", []) if isinstance(data.get("rooms", []), list) else [None], 1):
        if not isinstance(room, dict) or _point(room.get("at")) is None:
            findings.append(Finding("TAC007", f"room {n} needs a label and 'at' [x, y]"))
            continue
        label, abbr = room.get("label"), room.get("abbr")
        if not isinstance(label, str) or not label.strip():
            findings.append(Finding("TAC007", f"room {n} has an empty label"))
            continue
        ok = _text_ok(label, f"room {n} label", findings)
        if abbr is not None:
            if not isinstance(abbr, str) or not 1 <= len(abbr.strip()) <= 3 or " " in abbr.strip():
                findings.append(Finding("TAC007", f"room {n} abbr must be 1 to 3 characters"))
                ok = False
            else:
                ok = _text_ok(abbr.strip(), f"room {n} abbr", findings) and ok
        if ok:
            plan["rooms"].append({"label": label.strip(), "at": _point(room["at"]),
                                  "abbr": abbr.strip() if abbr else None})
    for n, sym in enumerate(data.get("symbols", []) if isinstance(data.get("symbols", []), list) else [None], 1):
        if not isinstance(sym, dict) or _point(sym.get("at")) is None:
            findings.append(Finding("TAC007", f"symbol {n} needs 'type' and 'at' [x, y]"))
        elif sym.get("type") not in SYMBOL_TYPES:
            findings.append(Finding("TAC007", f"symbol {n} has unknown type {sym.get('type')!r}"))
        else:
            plan["symbols"].append({"type": sym["type"], "at": _point(sym["at"])})
    return plan, findings


# --- SVG subset -------------------------------------------------------------

STRUCTURAL = {"svg", "g", "title", "desc", "metadata"}
_NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def _pairs(text):
    nums = [float(v) for v in _NUM.findall(text or "")]
    return [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]


def _f(el, name):
    return float(_NUM.findall(el.get(name, "0"))[0]) if _NUM.findall(el.get(name, "0")) else 0.0


def import_svg(text, units_per_m=100.0):
    """Convert SVG text to a raw plan dict. Returns (data, findings)."""
    findings = []
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        return None, [Finding("TAC007", f"SVG is not well-formed: {exc}")]
    lines, rooms, title = [], [], ""
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if "transform" in el.attrib:
            findings.append(Finding("TAC007", f"SVG <{tag}> has a transform attribute (not supported)"))
            continue
        if tag == "title" and not title:
            title = (el.text or "").strip()
        if tag in STRUCTURAL:
            continue
        route = "route" in el.get("class", "").split() or "stroke-dasharray" in el.attrib
        if tag == "line":
            pts = [(_f(el, "x1"), _f(el, "y1")), (_f(el, "x2"), _f(el, "y2"))]
        elif tag in ("polyline", "polygon"):
            pts = _pairs(el.get("points"))
            if tag == "polygon" and pts:
                pts.append(pts[0])
        elif tag == "rect":
            x, y, w, h = _f(el, "x"), _f(el, "y"), _f(el, "width"), _f(el, "height")
            pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
        elif tag == "text":
            rooms.append({"label": "".join(el.itertext()).strip(), "at": (_f(el, "x"), _f(el, "y")),
                          "abbr": el.get("data-abbr")})
            continue
        else:
            findings.append(Finding("TAC008", f"SVG element <{tag}> is not supported (skipped)"))
            continue
        lines.append((route, pts))
    ys = [p[1] for _, pts in lines for p in pts] + [r["at"][1] for r in rooms]
    ymax = max(ys) if ys else 0.0

    def conv(p):  # SVG is Y down; plans are Y up
        return [round(p[0] / units_per_m, 4), round((ymax - p[1]) / units_per_m, 4)]

    data = {"title": title, "walls": [], "routes": [], "rooms": [], "symbols": []}
    for route, pts in lines:
        data["routes" if route else "walls"].append([conv(p) for p in pts])
    for r in rooms:
        room = {"label": r["label"], "at": conv(r["at"])}
        if r["abbr"]:
            room["abbr"] = r["abbr"]
        data["rooms"].append(room)
    return data, findings


def load(path, units_per_m=100.0):
    """Read a .json or .svg plan. Raises OSError for unreadable files."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".svg":
        data, findings = import_svg(text, units_per_m)
        if data is None:
            return None, findings
        plan, more = validate(data)
        return plan, findings + more
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [Finding("TAC007", f"bad JSON: {exc}")]
    return validate(data)
