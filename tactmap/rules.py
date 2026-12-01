"""Layout and checks: scale, spacing rules TAC001-TAC009, and label placement."""
from dataclasses import dataclass, field

from . import geometry as g
from .braille import PRESETS, translate
from .plan import Finding

# Map constants in mm (this project's choices).
THICKNESS = 2.0
MARGIN = 10.0
WALL_W, WALL_H = 2.0, 1.5
ROUTE_W, ROUTE_H = 1.2, 0.8
DASH_ON, DASH_OFF = 4.0, 3.0
SYMBOL_SIZE, SYMBOL_H = 8.0, 1.5
MIN_FEATURE = 3.0
MAX_ROOMS, MAX_SYMBOLS = 12, 10


@dataclass
class Options:
    preset: str = "ada-2010"
    plate: tuple = (280.0, 215.0)
    scale: float = None  # overrides the plan scale
    min_gap: float = 3.0

    @property
    def dots(self):
        return PRESETS[self.preset]

    @property
    def title_h(self):
        return self.dots["line_pitch"] + self.dots["base"]


@dataclass
class Result:
    plan: dict
    opts: Options
    findings: list = field(default_factory=list)
    scale: float = None
    segments: list = field(default_factory=list)  # (kind, polyline index, segment index, p, q) in mm
    symbols: list = field(default_factory=list)  # (type, center) in mm
    labels: list = field(default_factory=list)  # (room, text used, cells, raw box)
    key: list = field(default_factory=list)  # (abbr, label)
    title_cells: list = field(default_factory=list)

    @property
    def errors(self):
        return sum(f.severity == "error" for f in self.findings)

    @property
    def warnings(self):
        return sum(f.severity == "warning" for f in self.findings)

    def drawing_area(self):
        w, h = self.opts.plate
        return (MARGIN, MARGIN, w - MARGIN, h - MARGIN - self.opts.title_h)


def label_size(n_cells, dots):
    """Braille block of one line: (width, height) in mm."""
    return n_cells * dots["cell_pitch"], 2 * dots["dot_pitch"] + dots["base"]


def symbol_box(center):
    h = SYMBOL_SIZE / 2
    return (center[0] - h, center[1] - h, center[0] + h, center[1] + h)


def place_label(n_cells, anchor, res, placed):
    """Rule 4: try the centered box, then 8 offsets. Returns the raw block box or None."""
    gap = res.opts.min_gap
    w, h = label_size(n_cells, res.opts.dots)
    gw, gh = w + 2 * gap, h + 2 * gap
    ox, oy = gw / 2 + gap, gh / 2 + gap
    offsets = [(0, 0), (0, oy), (0, -oy), (ox, 0), (-ox, 0), (ox, oy), (-ox, oy), (ox, -oy), (-ox, -oy)]
    area = res.drawing_area()
    for dx, dy in offsets:
        cx, cy = anchor[0] + dx, anchor[1] + dy
        raw = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        grown = (raw[0] - gap, raw[1] - gap, raw[2] + gap, raw[3] + gap)
        if not g.box_inside(grown, area):
            continue
        if any(g.box_segment_distance(raw, s[3], s[4]) < gap for s in res.segments):
            continue
        if any(g.boxes_overlap(grown, other) for other in placed):
            continue
        if any(g.boxes_overlap(grown, symbol_box(c)) for _, c in res.symbols):
            continue
        return raw
    return None


def _check_spacing(res):
    gap, segs = res.opts.min_gap, res.segments
    for kind, _, _, p, q in segs:
        length = g.segment_distance(p, p, q, q)[0]
        if length < MIN_FEATURE:
            mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            res.findings.append(Finding("TAC003", f"{kind} segment {length:.1f} mm long (min {MIN_FEATURE:.1f})", mid))
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            a, b = segs[i], segs[j]
            if a[0] == b[0] and a[1] == b[1] and abs(a[2] - b[2]) == 1:
                continue  # adjacent segments of one polyline
            d, c1, c2 = g.segment_distance(a[3], a[4], b[3], b[4])
            if g.TOUCH < d < gap:
                mid = ((c1[0] + c2[0]) / 2, (c1[1] + c2[1]) / 2)
                res.findings.append(Finding("TAC002", f"lines {d:.1f} mm apart (need {gap:.1f})", mid))
    for n, (kind, c) in enumerate(res.symbols):
        box = symbol_box(c)
        near = [s for s in segs if g.box_segment_distance(box, s[3], s[4]) < gap]
        if near:
            res.findings.append(Finding("TAC006", f"{kind} symbol is closer than {gap:.1f} mm to a line", c))
        for kind2, c2 in res.symbols[n + 1:]:
            if g.box_distance(box, symbol_box(c2)) < gap:
                res.findings.append(Finding("TAC006", f"{kind} and {kind2} symbols are closer than {gap:.1f} mm", c))


def _place_rooms(res, origin):
    placed = []
    for room in res.plan["rooms"]:
        anchor = g.to_map(room["at"], origin, res.scale, MARGIN)
        raw = place_label(len(translate(room["label"])), anchor, res, placed)
        text = room["label"]
        if raw is None and room["abbr"]:
            raw = place_label(len(translate(room["abbr"])), anchor, res, placed)
            text = room["abbr"]
            if raw is not None:
                res.key.append((room["abbr"], room["label"]))
                res.findings.append(Finding("TAC004", f"label '{room['label']}' replaced by '{room['abbr']}' (see key)", anchor))
        if raw is None:
            why = "and its abbreviation do not fit" if room["abbr"] else "does not fit and has no abbr"
            res.findings.append(Finding("TAC005", f"label '{room['label']}' {why}", anchor))
            continue
        gap = res.opts.min_gap
        placed.append((raw[0] - gap, raw[1] - gap, raw[2] + gap, raw[3] + gap))
        res.labels.append((room, text, translate(text), raw))


def analyze(plan, opts, findings=()):
    """Run all checks and the label placement. Input findings (TAC007/TAC008) come first."""
    res = Result(plan, opts, list(findings))
    if plan is None or res.errors:
        return res  # input errors: no layout
    pts = [p for line in plan["walls"] + plan["routes"] for p in line]
    pts += [r["at"] for r in plan["rooms"]] + [s["at"] for s in plan["symbols"]]
    xmin, ymin = min(p[0] for p in pts), min(p[1] for p in pts)
    dx, dy = max(p[0] for p in pts) - xmin, max(p[1] for p in pts) - ymin
    w, h = opts.plate
    given = opts.scale or plan["scale"]
    res.scale = given or g.fit_scale(w, h, MARGIN, dx, dy, opts.title_h)
    need_w, need_h = dx * res.scale + 2 * MARGIN, dy * res.scale + 2 * MARGIN + opts.title_h
    if given and (need_w > w + 1e-9 or need_h > h + 1e-9):
        res.findings.append(Finding("TAC001", f"drawing needs {need_w:.1f} x {need_h:.1f} mm at scale "
                                              f"{res.scale:g} mm/m; plate is {w:g} x {h:g} mm"))
    elif res.scale < 0.5:
        res.findings.append(Finding("TAC001", "plan is too large to fit the plate at 0.5 mm/m"))
    if plan["title"]:
        res.title_cells = translate(plan["title"])
        tw = label_size(len(res.title_cells), opts.dots)[0]
        if tw > w - 2 * MARGIN:
            res.findings.append(Finding("TAC001", f"title needs {tw:.1f} mm; plate allows {w - 2 * MARGIN:g} mm"))
    if res.errors:
        return res
    origin = (xmin, ymin)
    for kind, key in (("wall", "walls"), ("route", "routes")):
        for n, line in enumerate(plan[key]):
            mp = [g.to_map(p, origin, res.scale, MARGIN) for p in line]
            res.segments += [(kind, n, i, mp[i], mp[i + 1]) for i in range(len(mp) - 1)]
    res.symbols = [(s["type"], g.to_map(s["at"], origin, res.scale, MARGIN)) for s in plan["symbols"]]
    _check_spacing(res)
    if len(plan["rooms"]) > MAX_ROOMS or len(plan["symbols"]) > MAX_SYMBOLS:
        res.findings.append(Finding("TAC009", f"{len(plan['rooms'])} room labels and {len(plan['symbols'])} "
                                              f"symbols (limits {MAX_ROOMS} and {MAX_SYMBOLS}); map may be cluttered"))
    _place_rooms(res, origin)
    return res
