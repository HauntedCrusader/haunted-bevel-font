"""Haunted Bevel Mono: every glyph gets the same advance width.

Works on a font that is already chamfered (straight lines only):

- glyphs wider than the cell are squeezed horizontally and then thickened
  back horizontally only, so stems keep their weight (very wide letters such
  as Ш, Љ, Ǌ only as far as their counters stay open);
- narrow glyphs are centred;
- i, l, I, j and 1 get chamfered serifs, ι a longer foot, and 0 a bar, so
  they never look alike.
"""

import unicodedata
from itertools import pairwise

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

from .geometry import Shape, area, bar, crossings_h, embolden_h, move, union
from .glyphs import contours_from_recording

MARGIN = 30  # minimum space between the ink and the edges of the cell
OPENING = 0.3  # narrowest opening that thickening may leave, × stem
PANOSE_MONOSPACED = 9
# glyphs that take the serifs of another letter
SERIF_FORMS = {"ı": "i", "ȷ": "j", "Ι": "I", "ł": "l", "ŀ": "l"}
# letters whose narrow notches close when the squeezed stems are thickened
# back: they stay as squeezed (lighter, but open)
SQUEEZED_ONLY = set("ѦѧѨѩΏ")
# two letters drawn side by side in one glyph, which squeezing pushed together
SIDE_BY_SIDE = set("Ѹѹ")


class _Cell:
    """Measurements shared by every glyph of the Mono."""

    def __init__(self, font: TTFont, width: int, margin: int):
        glyph_set, cmap = font.getGlyphSet(), font.getBestCmap()
        pen = BoundsPen(glyph_set)
        glyph_set[cmap[ord("l")]].draw(pen)
        self.stem = pen.bounds[2] - pen.bounds[0]
        self.width = width
        self.margin = margin
        self.max_ink = width - 2 * margin
        self.xh = font["OS/2"].sxHeight
        self.cap = font["OS/2"].sCapHeight
        self.serif = round(self.stem * 0.85)  # thickness of the serifs
        self.cut = round(self.serif * 0.35)


def _holes(shape: Shape) -> int:
    """How many counters (closed holes) the shape has once merged."""
    return sum(1 for c in union(shape) if area(c) > 0)


GAP = 0.35  # least space between letters side by side in one Mono glyph, × stem


def _columns(shape: Shape) -> list[tuple[float, float]]:
    """The x ranges of the letters side by side in a glyph (contours whose x
    ranges overlap are one letter; marks above join the letter they sit on)."""
    ranges = sorted((min(x for x, _ in c), max(x for x, _ in c)) for c in shape)
    columns = []
    for a, b in ranges:
        if columns and a <= columns[-1][1]:
            columns[-1] = (columns[-1][0], max(columns[-1][1], b))
        else:
            columns.append((a, b))
    return columns


def _parts(shape: Shape) -> int:
    """How many separate pieces the shape has once merged."""
    return sum(1 for c in union(shape) if area(c) < 0)


def _dilated(shape: Shape, d: float) -> Shape:
    """The shape grown d in every direction: openings narrower than 2d close."""
    return [c for dx in (-d, 0, d) for dy in (-d, 0, d) for c in move(shape, dx, dy)]


def _thickening(shape: Shape, cell: _Cell, sx: float) -> float:
    """How much to thicken each side of the stems back after squeezing by sx.

    Very wide letters (Ш, Љ, Ѩ, Ǌ…) are thickened only as far as their
    counters stay open: at least about half a stem between strokes.
    """
    d = cell.stem * (1 - sx) / 2 if sx < 1 else 0
    if not d:
        return d
    ys = [p[1] for c in shape for p in c]
    y0, y1 = min(ys), max(ys)
    strokes = max(
        len(crossings_h(shape, y0 + (y1 - y0) * k)) // 2 for k in (0.2, 0.35, 0.5, 0.65, 0.8)
    )
    if strokes > 1:
        min_gap = max(cell.stem * 0.55, 40)
        widest_stem = (cell.max_ink - (strokes - 1) * min_gap) / strokes
        d = min(d, max(0, (widest_stem - cell.stem * sx) / 2))
    return d


def _fit(
    shape: Shape, cell: _Cell, squeezed_only: bool = False, side_by_side: bool = False
) -> Shape:
    """Squeeze (if too wide) and centre the glyph in the cell."""
    xs = [p[0] for c in shape for p in c]
    x_min, x_max = min(xs), max(xs)
    ink = x_max - x_min
    sx = min(1, cell.max_ink / ink) if ink else 1
    d = 0 if squeezed_only else _thickening(shape, cell, sx)
    dx = (cell.width - ink * sx) / 2
    squeeze = lambda x: (x - x_min) * sx + dx  # noqa: E731
    # Letters side by side in one glyph (Ѹ's О and у): squeezed together,
    # the space between them closed up. Each letter is squeezed on its
    # own, and the space between them kept at GAP × stem at least.
    columns = _columns(shape)
    if side_by_side and sx < 1 and len(columns) > 1:
        gaps = [b[0] - a[1] for a, b in pairwise(columns)]
        if min(gaps) * sx - 2 * d < cell.stem * GAP:
            sx2 = sx
            for _ in range(3):  # d depends on how much the letters are squeezed
                d = 0 if squeezed_only else _thickening(shape, cell, sx2)
                space = [max(g * sx2, cell.stem * GAP + 2 * d) for g in gaps]
                widths = sum(b - a for a, b in columns)
                sx2 = (cell.max_ink - sum(space)) / widths
            starts, x = [], dx
            for (a, b), g in zip(columns, [*space, 0], strict=True):
                starts.append((a, x))
                x += (b - a) * sx2 + g
            dx2 = (cell.width - (x - dx)) / 2 - dx

            def squeeze(x, starts=starts, sx2=sx2, dx2=dx2):
                a, start = next(st for st in reversed(starts) if x >= st[0] - 1e-6)
                return start + (x - a) * sx2 + dx2

            sx = sx2

    def squeezed(d):
        out = []
        for c in shape:
            pts = [(squeeze(x), y) for x, y in c]
            ys = [y for _, y in c]
            accent = min(ys) > cell.xh * 0.95 and max(ys) - min(ys) < cell.cap * 0.3
            if d and not accent:  # dots, titlo… are only squeezed
                pts = embolden_h(pts, d)
            out.append(pts)
        return out

    out = squeezed(d)
    if d:
        # Thickening back must not close an opening that squeezing left
        # open (Ώ's feet, ѩ's notches): an opening narrower than OPENING ×
        # stem counts as closed. If it would, thicken less.
        # Nor may it join parts that squeezing left apart (Ѹ's О and у).
        gap = cell.stem * OPENING / 2
        thin = squeezed(0)
        holes, near = _holes(thin), _holes(_dilated(thin, gap))
        parts = _parts(_dilated(thin, gap))
        for k in (0.75, 0.5, 0.25, 0):
            grown = _dilated(out, gap)
            if _holes(out) <= holes and _holes(grown) <= near and _parts(grown) >= parts:
                break
            out = squeezed(d * k)
    return out


def _move_stem(shape: Shape, stem_x0, stem_x1, target_x):
    """Move the glyph so its stem is centred on target_x; returns the moved
    shape and the stem's new edges."""
    offset = target_x - (stem_x0 + stem_x1) / 2
    shape = [[(x + offset, y) for x, y in c] for c in shape]
    return shape, stem_x0 + offset, stem_x1 + offset


def _keep_side_marks_in_cell(shape: Shape, stem, x0, x1, cell: _Cell):
    """ľ: centring the stem of l pushes the caron (an apostrophe right of the
    stem) out of the cell. Slide the letter left, as far as its top-left serif
    stays in the cell; if that is not enough, narrow the apostrophe (as the
    Mono already does for ď and ť). Returns the shape and the stem's edges."""
    W, margin = cell.width, cell.margin
    side = {i for i, c in enumerate(shape) if c is not stem and min(x for x, _ in c) >= x1 - 1}
    right = max((x for i in side for x, _ in shape[i]), default=0)
    if right <= W:
        return shape, x0, x1
    excess = right - (W - margin)
    slide = min(excess, max(0, x0 - W * 0.2 - margin))  # the top-left serif stays in
    shape = [[(x - slide, y) for x, y in c] for c in shape]
    x0, x1 = x0 - slide, x1 - slide
    squeeze = excess - slide
    if squeeze > 0:
        left = min(x for i in side for x, _ in shape[i])
        k = (right - slide - left - squeeze) / (right - slide - left)
        shape = [
            [(left + (x - left) * k, y) for x, y in c] if i in side else c
            for i, c in enumerate(shape)
        ]
    return shape, x0, x1


def _serifs(shape: Shape, original: Shape, ch: str, cell: _Cell) -> Shape:
    """Add the distinguishing serifs and bars of i, l, I, j, 1, ι and 0."""
    W, cap, xh, t, cut = cell.width, cell.cap, cell.xh, cell.serif, cell.cut
    mid = W / 2
    if ch == "I":
        shape.append(bar(mid - W * 0.28, cap - t, mid + W * 0.28, cap, cut))
        shape.append(bar(mid - W * 0.28, 0, mid + W * 0.28, t, cut))
    elif ch in ("i", "l", "j"):
        # l's top: that of its stem (ĺ's acute stands higher)
        top = (
            xh
            if ch in "ij"
            else max(y for c in original if min(y for _, y in c) < xh * 0.5 for _, y in c)
        )
        # the stem: the tallest contour going down from the x-height/top
        # (not ŀ's dot), measured near its top (not across ł's stroke)
        stem = max(
            (c for c in shape if min(y for _, y in c) < top * 0.5),
            key=lambda c: max(y for _, y in c) - min(y for _, y in c),
        )
        x0 = min(x for x, _ in stem)
        x1 = max(x for x, _ in stem)
        if ch == "l":
            xs = crossings_h([stem], top * 0.85)
            x0, x1 = xs[0], xs[-1]
        if ch == "j":
            x0 = x1 - cell.stem
        # the stem is centred (i, l) or a little to the right (j)
        target = mid + (W * 0.08 if ch == "j" else 0)
        shape, x0, x1 = _move_stem(shape, x0, x1, target)
        if ch == "l":
            shape, x0, x1 = _keep_side_marks_in_cell(shape, stem, x0, x1, cell)
        shape.append(bar(x0 - W * 0.2, top - t, x1, top, cut))  # top-left serif
        if ch == "i":
            shape.append(bar(mid - W * 0.3, 0, mid + W * 0.3, t, cut))
        if ch == "l":
            shape.append(bar(x0, 0, x1 + W * 0.22, t, cut))
    elif ch == "ι":
        # Greek iota: no Latin serifs (it must not read as i), but a longer foot
        stem = next(c for c in shape if min(y for _, y in c) < xh * 0.5)
        x0 = min(x for x, _ in stem)
        x1 = x0 + cell.stem
        shape, x0, x1 = _move_stem(shape, x0, x1, mid - W * 0.12)
        shape.append(bar(x0, 0, x1 + W * 0.3, t, cut))
    elif ch == "0":
        # zero with a bar (never confused with O)
        height = round(cap * 0.28)
        half = cell.stem / 2
        shape.append(
            bar(
                mid - half, cap / 2 - height / 2, mid + half, cap / 2 + height / 2, round(cut * 0.6)
            )
        )
    elif ch == "1":
        shape.append(bar(mid - W * 0.28, 0, mid + W * 0.28, t, cut))
    return shape


def _base_letters(font: TTFont) -> dict[str, str]:
    """Glyph name → the letter whose serif rules apply. When a glyph serves
    several characters (Latin I is also Cyrillic І and Ӏ), the lowest code
    point names it, so the Latin rules apply."""
    letters = {}
    for codepoint, name in sorted(font.getBestCmap().items()):
        letters.setdefault(name, chr(codepoint))
    for name, ch in letters.items():
        letters[name] = SERIF_FORMS.get(ch, unicodedata.normalize("NFD", ch)[0])
    return letters


def make_monospace(font: TTFont, width: int, margin: int = MARGIN):
    """Make every glyph `width` wide (combining marks stay zero-width)."""
    glyph_set, glyf, hmtx = font.getGlyphSet(), font["glyf"], font["hmtx"]
    cell = _Cell(font, width, margin)
    letters = _base_letters(font)
    chars = {}  # glyph name → its character (the lowest code point)
    for codepoint, name in sorted(font.getBestCmap().items()):
        chars.setdefault(name, chr(codepoint))
    new = {}
    for name in font.getGlyphOrder():
        if hmtx[name][0] == 0:
            continue  # combining marks
        recording = DecomposingRecordingPen(glyph_set)
        glyph_set[name].draw(recording)
        shape = contours_from_recording(recording.value)
        if not shape:
            new[name] = []
            continue
        ch = chars.get(name, "")
        fitted = _fit(shape, cell, ch in SQUEEZED_ONLY, ch in SIDE_BY_SIDE)
        new[name] = _serifs(fitted, shape, letters.get(name, ""), cell)
    for name, shape in new.items():
        pen = TTGlyphPen(None)
        for c in shape:
            pen.moveTo((round(c[0][0]), round(c[0][1])))
            for p in c[1:]:
                pen.lineTo((round(p[0]), round(p[1])))
            pen.closePath()
        glyf[name] = pen.glyph()
    for name in new:
        glyf[name].recalcBounds(glyf)
        hmtx[name] = (width, getattr(glyf[name], "xMin", 0))
    if "GPOS" in font:
        del font["GPOS"]  # kerning and mark positions no longer fit
    font["post"].isFixedPitch = 1
    font["OS/2"].panose.bProportion = PANOSE_MONOSPACED
    font["OS/2"].xAvgCharWidth = width
    font["hhea"].advanceWidthMax = max(m[0] for m in hmtx.metrics.values())
