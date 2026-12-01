"""Closed triangle shells for the map and key, and binary STL output."""
import math
import struct

from . import rules as R
from .braille import block_dots, translate

NOTCH = 6.0  # mm, 45 degree cut at the top-left corner
SKIRT = 0.05  # mm, parts start this far below the plate top so slicers merge them
KEY_MARGIN = 4.0


def stack(rings, bottom, top):
    """Closed shell from rings of equal size (each CCW from above), a bottom point and a top point."""
    verts = [bottom] + [p for ring in rings for p in ring] + [top]
    n, faces = len(rings[0]), []
    idx = lambda r, j: 1 + r * n + j % n  # noqa: E731
    for j in range(n):
        faces.append((0, idx(0, j + 1), idx(0, j)))
        for r in range(len(rings) - 1):
            faces.append((idx(r, j), idx(r, j + 1), idx(r + 1, j + 1)))
            faces.append((idx(r, j), idx(r + 1, j + 1), idx(r + 1, j)))
        faces.append((idx(len(rings) - 1, j), idx(len(rings) - 1, j + 1), len(verts) - 1))
    return verts, faces


def prism(poly, z0, z1):
    """Convex polygon extruded from z0 to z1."""
    area = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
               for i in range(len(poly)))
    if area < 0:
        poly = poly[::-1]
    cx, cy = sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)
    return stack([[(x, y, z0) for x, y in poly], [(x, y, z1) for x, y in poly]], (cx, cy, z0), (cx, cy, z1))


def regular(c, radius, n, start=0.0):
    return [(c[0] + radius * math.cos(start + 2 * math.pi * k / n),
             c[1] + radius * math.sin(start + 2 * math.pi * k / n)) for k in range(n)]


def bar(p, q, width):
    """Rectangle of the given width along p-q."""
    length = math.dist(p, q)
    nx, ny = -(q[1] - p[1]) / length * width / 2, (q[0] - p[0]) / length * width / 2
    return [(p[0] + nx, p[1] + ny), (p[0] - nx, p[1] - ny), (q[0] - nx, q[1] - ny), (q[0] + nx, q[1] + ny)]


def dot_cap(x, y, top, dots, segments=16, rings=4):
    """Spherical cap dot with a short skirt below the plate top."""
    r, h = dots["base"] / 2, dots["height"]
    big_r = (r * r + h * h) / (2 * h)
    zc = top + h - big_r
    phi_max = math.asin(min(1.0, r / big_r))
    ring_list = [[(px, py, top - SKIRT) for px, py in regular((x, y), r, segments)]]
    for i in range(rings):
        phi = phi_max * (rings - i) / rings
        z = zc + big_r * math.cos(phi)
        ring_list.append([(px, py, z) for px, py in regular((x, y), big_r * math.sin(phi), segments)])
    return stack(ring_list, (x, y, top - SKIRT), (x, y, top + h))


def plate(w, h, thickness):
    return prism([(0, 0), (w, 0), (w, h), (NOTCH, h), (0, h - NOTCH)], 0.0, thickness)


def symbol_shells(kind, c, z0, z1):
    s = R.SYMBOL_SIZE / 2
    if kind == "you_are_here":
        return [prism(regular(c, s, 16), z0, z1)]
    if kind == "entrance":
        return [prism([(c[0] - s, c[1] - s), (c[0] + s, c[1] - s), (c[0], c[1] + s)], z0, z1)]
    if kind == "stairs":
        t = R.SYMBOL_SIZE / 5
        return [prism([(c[0] - s, c[1] + k - t / 2), (c[0] + s, c[1] + k - t / 2),
                       (c[0] + s, c[1] + k + t / 2), (c[0] - s, c[1] + k + t / 2)], z0, z1)
                for k in (-2 * t, 0.0, 2 * t)]
    if kind == "elevator":
        return [prism(regular(c, s * math.sqrt(2), 4, math.pi / 4), z0, z1)]
    return [prism(regular(c, s, 4), z0, z1)]  # restroom: diamond


def dashes(p, q):
    """Dash pieces along p-q: DASH_ON mm on, DASH_OFF mm off."""
    length, out, t = math.dist(p, q), [], 0.0
    while t < length:
        end = min(t + R.DASH_ON, length)
        if end - t > 0.5:
            a, b = t / length, end / length
            out.append(((p[0] + (q[0] - p[0]) * a, p[1] + (q[1] - p[1]) * a),
                        (p[0] + (q[0] - p[0]) * b, p[1] + (q[1] - p[1]) * b)))
        t += R.DASH_ON + R.DASH_OFF
    return out


def map_dots(res):
    """All braille dot centers on the map: title then labels."""
    dots, (w, h) = res.opts.dots, res.opts.plate
    pts = block_dots(res.title_cells, R.MARGIN, h - R.MARGIN, dots) if res.title_cells else []
    for _, _, cells, raw in res.labels:
        pts += block_dots(cells, raw[0], raw[3], dots)
    return pts


def map_shells(res):
    t = R.THICKNESS
    w, h = res.opts.plate
    shells = [plate(w, h, t)]
    for kind, _, _, p, q in res.segments:
        if math.dist(p, q) < 1e-6:
            continue
        if kind == "wall":
            shells.append(prism(bar(p, q, R.WALL_W), t - SKIRT, t + R.WALL_H))
        else:
            shells += [prism(bar(a, b, R.ROUTE_W), t - SKIRT, t + R.ROUTE_H) for a, b in dashes(p, q)]
    vertices = {}
    for kind, n, i, p, q in res.segments:
        if kind == "wall":
            vertices[(n, i)] = p
            vertices[(n, i + 1)] = q
    shells += [prism(regular(v, R.WALL_W / 2, 8, math.pi / 8), t - SKIRT, t + R.WALL_H) for v in vertices.values()]
    for kind, c in res.symbols:
        shells += symbol_shells(kind, c, t - SKIRT, t + R.SYMBOL_H)
    shells += [dot_cap(x, y, t, res.opts.dots) for x, y in map_dots(res)]
    return shells


def key_lines(res):
    return [translate(f"{abbr} {label}") for abbr, label in res.key]


def key_layout(res):
    """Key plate size and dot centers, laid out like a braille label."""
    d, lines = res.opts.dots, key_lines(res)
    cells = max(len(c) for c in lines)
    w = 2 * KEY_MARGIN + d["base"] + (cells - 1) * d["cell_pitch"] + d["dot_pitch"]
    h = 2 * KEY_MARGIN + d["base"] + (len(lines) - 1) * d["line_pitch"] + 2 * d["dot_pitch"]
    pts = []
    for n, line in enumerate(lines):
        pts += block_dots(line, KEY_MARGIN, h - KEY_MARGIN - n * d["line_pitch"], d)
    return w, h, pts


def key_shells(res):
    w, h, pts = key_layout(res)
    return [plate(w, h, R.THICKNESS)] + [dot_cap(x, y, R.THICKNESS, res.opts.dots) for x, y in pts]


def triangles(shells):
    for verts, faces in shells:
        for a, b, c in faces:
            yield verts[a], verts[b], verts[c]


def write_stl(path, shells, header=b"tactmap"):
    tris = list(triangles(shells))
    with open(path, "wb") as fh:
        fh.write(header.ljust(80, b" ")[:80])
        fh.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            u = [b[i] - a[i] for i in range(3)]
            v = [c[i] - a[i] for i in range(3)]
            n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            ln = math.sqrt(sum(x * x for x in n)) or 1.0
            fh.write(struct.pack("<12fH", *(x / ln for x in n), *a, *b, *c, 0))
    return len(tris)


def is_watertight(shell):
    """Every directed edge is used once and its reverse once."""
    _, faces = shell
    edges = {}
    for f in faces:
        for i in range(3):
            e = (f[i], f[(i + 1) % 3])
            edges[e] = edges.get(e, 0) + 1
    return all(n == 1 and edges.get((b, a)) == 1 for (a, b), n in edges.items())
