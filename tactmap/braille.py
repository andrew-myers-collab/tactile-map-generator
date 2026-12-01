"""Uncontracted UEB translation and dot presets.

Copied from the braille-label-generator rules (not imported from that repository).
"""
import string

# Dot sizes in mm. Sources: 2010 ADA Table 703.3.1 midpoints, UKAAF B008 (2017), NLS Spec 800 (2008).
PRESETS = {
    "ada-2010": {"base": 1.55, "height": 0.75, "dot_pitch": 2.40, "cell_pitch": 6.85, "line_pitch": 10.10},
    "ukaaf-b008": {"base": 1.50, "height": 0.50, "dot_pitch": 2.50, "cell_pitch": 6.00, "line_pitch": 10.00},
    "nls-800": {"base": 1.44, "height": 0.48, "dot_pitch": 2.34, "cell_pitch": 6.22, "line_pitch": 10.16},
}


class BrailleError(ValueError):
    """Text that the rules cannot translate."""


def _bits(dots):
    return sum(1 << (int(d) - 1) for d in dots)


_A_TO_J = ["1", "12", "14", "145", "15", "124", "1245", "125", "24", "245"]
LETTERS = {}
for _i, _d in enumerate(_A_TO_J):
    LETTERS["abcdefghij"[_i]] = _bits(_d)
    LETTERS["klmnopqrst"[_i]] = _bits(_d) | 0x04
for _i, _ch in enumerate("uvxyz"):
    LETTERS[_ch] = _bits(_A_TO_J[_i]) | 0x24
LETTERS["w"] = _bits("2456")
PUNCT = {",": _bits("2"), ".": _bits("256"), "?": _bits("236"), "!": _bits("235"),
         "-": _bits("36"), "'": _bits("3"), ":": _bits("25"), ";": _bits("23")}
CAPITAL, NUMERIC, GRADE1 = _bits("6"), _bits("3456"), _bits("56")


def translate(text):
    """Return the list of cell bit masks for text (space = 0)."""
    if not text or not text.strip():
        raise BrailleError("empty text")
    cells, numeric, caps_word = [], False, False
    for i, ch in enumerate(text):
        if ch in string.digits:
            if not numeric:
                cells.append(NUMERIC)
                numeric = True
            cells.append(LETTERS["abcdefghij"["1234567890".index(ch)]])
            continue
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if numeric and ch in ",." and nxt in string.digits and nxt:
            cells.append(PUNCT[ch])  # decimal point or digit comma keeps numeric mode
            continue
        after_number, numeric = numeric, False
        if ch == " ":
            cells.append(0)
        elif ch in PUNCT:
            cells.append(PUNCT[ch])
        elif ch in string.ascii_letters:
            if i == 0 or text[i - 1] not in string.ascii_letters:
                end = i
                while end < len(text) and text[end] in string.ascii_letters:
                    end += 1
                run = text[i:end]
                caps_word = len(run) >= 2 and run.isupper()
                if caps_word:
                    cells += [CAPITAL, CAPITAL]
            if ch.isupper() and not caps_word:
                cells.append(CAPITAL)
            elif after_number and ch in "abcdefghij":
                cells.append(GRADE1)
            cells.append(LETTERS[ch.lower()])
        else:
            raise BrailleError(f"unsupported character {ch!r} at position {i + 1}")
    return cells


def to_unicode(cells):
    return "".join(chr(0x2800 + c) for c in cells)


def dots_of(cell):
    """Dot numbers 1..6 raised in one cell."""
    return [k for k in range(1, 7) if cell & (1 << (k - 1))]


def block_dots(cells, x0, y_top, p):
    """Dot centers (x, y), Y up, for one braille line whose block starts at x0 and has its top at y_top."""
    out = []
    for c, cell in enumerate(cells):
        for k in dots_of(cell):
            col, row = (0 if k <= 3 else 1), (k - 1) % 3
            out.append((x0 + p["base"] / 2 + c * p["cell_pitch"] + col * p["dot_pitch"],
                        y_top - p["base"] / 2 - row * p["dot_pitch"]))
    return out
