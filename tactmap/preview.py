"""SVG preview of the map for sighted helpers. 1 SVG unit = 1 mm."""
from xml.sax.saxutils import escape

from . import mesh
from . import rules as R


def preview_svg(res):
    w, h = res.opts.plate
    y = lambda v: h - v  # noqa: E731  (map is Y up, SVG is Y down)
    pts = lambda ps: " ".join(f"{px:.2f},{y(py):.2f}" for px, py in ps)  # noqa: E731
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}mm" height="{h:g}mm" viewBox="0 0 {w:g} {h:g}">',
           f'<polygon points="{pts([(0, 0), (w, 0), (w, h), (mesh.NOTCH, h), (0, h - mesh.NOTCH)])}" '
           'fill="#f4f1ea" stroke="#555" stroke-width="0.4"/>']
    for kind, _, _, p, q in res.segments:
        if kind == "wall":
            out.append(f'<polyline points="{pts([p, q])}" stroke="#222" stroke-width="{R.WALL_W}" '
                       'stroke-linecap="round" fill="none"/>')
        else:
            out.append(f'<polyline points="{pts([p, q])}" stroke="#36c" stroke-width="{R.ROUTE_W}" '
                       f'stroke-dasharray="{R.DASH_ON:g} {R.DASH_OFF:g}" fill="none"/>')
    for kind, c in res.symbols:
        for verts, _ in mesh.symbol_shells(kind, c, 0, 1):
            ring = [v[:2] for v in verts[1:len(verts) // 2]]  # bottom ring of the prism
            out.append(f'<polygon points="{pts(ring)}" fill="#c63" opacity="0.8"><title>{kind}</title></polygon>')
    r = res.opts.dots["base"] / 2
    out += [f'<circle cx="{x:.2f}" cy="{y(yy):.2f}" r="{r:g}" fill="#111"/>' for x, yy in mesh.map_dots(res)]
    if res.plan["title"]:
        tx = R.MARGIN + len(res.title_cells) * res.opts.dots["cell_pitch"] + 4
        out.append(f'<text x="{tx:.2f}"y="{y(h - R.MARGIN - 4):.2f}" font-size="4" '
                   f'fill="#aaa">{escape(res.plan["title"])}</text>')
    for _, text, _, raw in res.labels:
        out.append(f'<text x="{raw[0]:.2f}" y="{y(raw[1]) + 3.5:.2f}" font-size="3" fill="#aaa">{escape(text)}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"
