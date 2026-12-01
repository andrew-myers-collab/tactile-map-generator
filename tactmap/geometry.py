"""2D geometry: segment distance, boxes, plan-to-map transform, fit scale."""
import math

TOUCH = 0.01  # mm; at or below this, two segments touch


def _clamp(v):
    return min(1.0, max(0.0, v))


def segment_distance(p1, q1, p2, q2):
    """Closest points of segments p1-q1 and p2-q2. Returns (distance, point_on_1, point_on_2)."""
    d1 = (q1[0] - p1[0], q1[1] - p1[1])
    d2 = (q2[0] - p2[0], q2[1] - p2[1])
    r = (p1[0] - p2[0], p1[1] - p2[1])
    a = d1[0] * d1[0] + d1[1] * d1[1]
    e = d2[0] * d2[0] + d2[1] * d2[1]
    f = d2[0] * r[0] + d2[1] * r[1]
    eps = 1e-12
    if a <= eps and e <= eps:
        s = t = 0.0
    elif a <= eps:
        s, t = 0.0, _clamp(f / e)
    else:
        c = d1[0] * r[0] + d1[1] * r[1]
        if e <= eps:
            s, t = _clamp(-c / a), 0.0
        else:
            b = d1[0] * d2[0] + d1[1] * d2[1]
            denom = a * e - b * b
            s = _clamp((b * f - c * e) / denom) if denom > eps else 0.0
            t = (b * s + f) / e
            if t < 0:
                s, t = _clamp(-c / a), 0.0
            elif t > 1:
                s, t = _clamp((b - c) / a), 1.0
    c1 = (p1[0] + d1[0] * s, p1[1] + d1[1] * s)
    c2 = (p2[0] + d2[0] * t, p2[1] + d2[1] * t)
    return math.dist(c1, c2), c1, c2


def box_segment_distance(box, p, q):
    """Distance from an axis box (x0, y0, x1, y1) to segment p-q; 0 when they meet."""
    x0, y0, x1, y1 = box
    for pt in (p, q):
        if x0 <= pt[0] <= x1 and y0 <= pt[1] <= y1:
            return 0.0
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return min(segment_distance(corners[i], corners[(i + 1) % 4], p, q)[0] for i in range(4))


def box_distance(a, b):
    """Gap between two axis boxes; 0 when they overlap or touch."""
    dx = max(0.0, b[0] - a[2], a[0] - b[2])
    dy = max(0.0, b[1] - a[3], a[1] - b[3])
    return math.hypot(dx, dy)


def boxes_overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def box_inside(box, outer):
    return box[0] >= outer[0] and box[1] >= outer[1] and box[2] <= outer[2] and box[3] <= outer[3]


def to_map(pt, origin, scale, margin):
    """Plan point in meters to map point in mm, Y up."""
    return (margin + (pt[0] - origin[0]) * scale, margin + (pt[1] - origin[1]) * scale)


def fit_scale(plate_w, plate_h, margin, dx, dy, title_h):
    """Largest scale (mm per m) that fits, rounded down to 0.5."""
    sx = (plate_w - 2 * margin) / dx if dx > 0 else math.inf
    sy = (plate_h - 2 * margin - title_h) / dy if dy > 0 else math.inf
    s = min(sx, sy)
    if math.isinf(s):
        return 10.0
    return math.floor(s * 2 + 1e-9) / 2
