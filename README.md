# tactile-map-generator

[![ci](https://github.com/andrew-myers-collab/tactile-map-generator/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/tactile-map-generator/actions/workflows/ci.yml)

## Problem
People who are blind or have low vision can learn a building layout from a raised-line map, but such
maps are slow to make by hand and easy to clutter. `tactmap` turns a simple floor plan (JSON or a small
SVG subset) into a printable raised-line map with braille labels. It checks spacing and clutter rules,
moves labels that do not fit to a braille key, and writes binary STL files plus an SVG preview.
Python standard library only.

## Quick start
```
python -m tactmap demo                                  # build every sample into demo-out/
python -m tactmap check samples/center.json             # spacing and clutter check
python -m tactmap build samples/center.json -o out/     # map.stl, key.stl, preview.svg, report.txt
python -m tactmap import-svg samples/simple.svg -o plan.json
python -m unittest discover -s tests -t .               # 49 tests
```
Options for `check` and `build`: `--preset ada-2010|ukaaf-b008|nls-800`, `--plate 280x215`,
`--scale S` (mm per m), `--min-gap G` (2.0 to 6.0 mm), `--format text|json`.
Exit codes: 0 no errors (warnings allowed), 1 one or more TAC errors, 2 usage error or unreadable file.

## Sample output
Real output of `python -m tactmap demo` (abridged to four samples):
```
center: scale 10.0 mm/m, plate 280 x 215 mm, 5 walls, 1 route, 5 symbols, 5 labels (1 in key), 0 errors, 1 warning
simple: scale 16.0 mm/m, plate 280 x 215 mm, 3 walls, 1 route, 0 symbols, 2 labels (0 in key), 0 errors, 0 warnings
tight: scale 10.0 mm/m, plate 280 x 215 mm, 4 walls, 0 routes, 0 symbols, 0 labels (0 in key), 1 error, 1 warning
    TAC003 warning: wall segment 2.0 mm long (min 3.0) near (60.0, 51.0) mm on the map
    TAC002 error: lines 1.5 mm apart (need 3.0) near (30.0, 30.8) mm on the map
transform: input not usable, 1 error, 1 warning
    TAC007 error: SVG <g> has a transform attribute (not supported)
    TAC008 warning: SVG element <circle> is not supported (skipped)
8 samples, 2 built, 6 with errors
```
`demo-out/center/report.txt`:
```
center: scale 10.0 mm/m, plate 280 x 215 mm, 5 walls, 1 route, 5 symbols, 5 labels (1 in key), 0 errors, 1 warning
TAC004 warning: label 'Storage Closet' replaced by 'sc' (see key) near (180.0, 130.0) mm on the map
Key:
  sc = Storage Closet
```
SVG preview of the center map (braille dots in black, print labels in light gray for sighted helpers):

![center preview](docs/preview.svg)

Rendered STL of the center map (OpenSCAD in GitHub Actions, real output):

![center map STL](docs/map.png)

## Plan format
Plan units are meters; map units are millimeters.
```json
{"title": "Demo Center", "scale": 10,
 "walls": [[[0,0],[20,0],[20,14],[0,14],[0,0]], [[8,0],[8,6]], [[8,8.5],[8,14]]],
 "routes": [[[2,1],[2,7],[14,7]]],
 "rooms": [{"label": "Lobby", "at": [4, 10], "abbr": "lb"}],
 "symbols": [{"type": "entrance", "at": [3.2, 0.8]}]}
```
- `scale` (mm per m, 2 to 50) is optional. Without it the tool fits the plan to the plate:
  `s = min((W - 2m) / dx, (H - 2m - title_h) / dy)`, rounded down to 0.5.
- `walls` and `routes` are polylines of 2 or more points. A gap in a wall is a doorway.
- `rooms`: `label`, anchor `at`, optional `abbr` (1 to 3 characters) for the key.
- `symbols`: `you_are_here` (cylinder), `entrance` (triangle), `stairs` (three bars), `elevator`
  (square), `restroom` (diamond).

Map constants (mm): plate 2.0 thick, margin 10, walls 2.0 wide x 1.5 high, routes 1.2 wide x 0.8 high
in 4 on / 3 off dashes, symbols 8 wide x 1.5 high, minimum feature 3.0. The plate has a 6 mm 45 degree
corner cut at the top-left so a reader can find the orientation. The braille title sits at the top.

## SVG subset
`import-svg` reads `line`, `polyline`, `polygon`, `rect`, and `text`. SVG user units per meter are set by
`--units-per-m` (default 100). The SVG Y axis is flipped so the plan is Y up.
- A shape with `class="route"` or a `stroke-dasharray` attribute becomes a route; other shapes are walls.
- `text` becomes a room; its `data-abbr` attribute gives the abbreviation. The first `<title>` is the map title.
- A `transform` attribute on any element is an error (TAC007). Other elements (`circle`, `path`, ...)
  are skipped with a TAC008 warning. Curves are not supported.

## Rules
| ID | Severity | Fires when |
|---|---|---|
| TAC001 | error | With a given scale, the drawing plus margins and title exceeds the plate. |
| TAC002 | error | Two segments that do not touch are closer than min_gap on the map. Adjacent segments of one polyline are skipped. One finding per pair. |
| TAC003 | warning | A wall or route segment is shorter than min_feature on the map. |
| TAC004 | warning | A room label was replaced by its abbreviation (key entry made). |
| TAC005 | error | A room label and its abbreviation both fail to fit, or abbr is missing when needed. |
| TAC006 | error | A symbol is closer than min_gap to a wall or route segment, or to another symbol. |
| TAC007 | error | Input error: bad JSON shape, polyline with fewer than 2 points, unknown symbol type, empty label, unsupported character, SVG `transform`. |
| TAC008 | warning | SVG element that is not supported (skipped and named). |
| TAC009 | warning | More than 12 room labels or more than 10 symbols. |

Segment distance uses the closest points of two segments with clamped parameters. A distance at or
below 0.01 mm means the segments touch (a joint or a crossing) and is not flagged.

## Placement method
Rooms are placed in input order. The box is the braille block (cells x cell pitch, one line) grown by
min_gap on each side. The tool tries the box centered on the anchor, then 8 offsets (N, S, E, W, NE,
NW, SE, SW) by half the box size plus min_gap. It accepts the first box that stays inside the plate
margin and below the title line, keeps the braille block at least min_gap from every wall and route
segment, and does not overlap a placed label box or a symbol. If no box fits, it repeats with `abbr`,
adds a key line (`abbr`, then the full label), and reports TAC004. If that also fails: TAC005.
The key is a separate plate (`key.stl`) laid out like a braille label, one line per entry.

## Braille presets
Uncontracted (grade 1) Unified English Braille: a-z, A-Z, 0-9, space, and `, . ? ! - ' : ;`, with
capital, capitals-word, numeric, and grade 1 indicators. Dots are spherical caps.
| Preset | Base | Height | Dot pitch | Cell pitch | Line pitch | Source |
|---|---|---|---|---|---|---|
| ada-2010 (default) | 1.55 | 0.75 | 2.40 | 6.85 | 10.10 | Midpoints of 2010 ADA Standards Table 703.3.1 |
| ukaaf-b008 | 1.50 | 0.50 | 2.50 | 6.00 | 10.00 | UKAAF B008, April 2017 |
| nls-800 | 1.44 | 0.48 | 2.34 | 6.22 | 10.16 | NLS Specification 800, 2008, section 3.2 |

Indicator rules follow ICEB, The Rules of Unified English Braille, Third Edition, 2024. General design
guidance (clutter, labels, keys) comes from BANA, Guidelines and Standards for Tactile Graphics, 2022
edition. The numeric defaults in this tool are this project's choices, not values quoted from BANA.

## Statement
A tactile reader should test every map before it is used. This tool checks spacing rules chosen by
this project; it does not check conformance with any guideline.

## Design notes
- `tactmap/geometry.py`: segment and box distances, transform, fit scale.
- `tactmap/plan.py`: JSON validation (TAC007) and the SVG subset import (TAC007, TAC008).
- `tactmap/rules.py`: layout, checks TAC001-TAC006 and TAC009, label placement.
- `tactmap/mesh.py`: every part is a closed shell (plate, wall bars, 8-sided joint prisms, route dashes,
  symbols, dot caps). The STL holds overlapping shells; parts start 0.05 mm below the plate top so a
  slicer merges them. A test checks that every edge of every shell is used once in each direction.
- `tactmap/braille.py`: a copy of the braille-label-generator translation rules, not an import.

## Limits
- No curves (`path`, arcs, Beziers), images, DXF, multiple floors, textures, area fills, or audio.
- No contracted (grade 2) braille. Labels are one braille line.
- The plate size is fixed by `--plate`; a large plan gets a small scale, and fine detail can be lost.
- Spacing is measured between line centers, not between line edges.
- Symbols must sit at least min_gap from routes too, so a "you are here" mark goes beside a route, not on it.

## Data
All data is synthetic. Sample plans are invented and do not show any real building.

## License
MIT, see `LICENSE`.
