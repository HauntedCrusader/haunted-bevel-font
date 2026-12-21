"""Accents and punctuation redrawn with straight lines only: horizontal,
vertical and 45°.

Runs right after chamfering and before the new letters are added (they copy
their accents from á, ä, Ê, Ș…, and so get the new ones).

Rajdhani draws every accented letter as one glyph, accent included, so each
letter is taken apart here: the contours that are not in the base letter are
the accent, and they are replaced by the new accent, drawn in the same place.

The shapes: square dots, a comma that is one 45° bar (also for the quotes),
a sharp tilde (/\\/), chevrons for the circumflex and caron, an octagonal
ring, a squared breve, and a cedilla and ogonek made of a stub and a 45° tail.
"""

import unicodedata

from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

from .geometry import (
    SQRT2,
    Box,
    Contour,
    Shape,
    bbox,
    crossings_h,
    make_clockwise,
    mirror_h,
    mirror_v,
    move,
    rotate180,
    stroke,
    union,
)
from .glyphs import contour_key, glyph_contours

# combining marks
GRAVE, ACUTE, CIRCUMFLEX, TILDE = "̀", "́", "̂", "̃"
MACRON, BREVE, DOT_ABOVE, DIERESIS = "̄", "̆", "̇", "̈"
RING, DOUBLE_ACUTE, CARON = "̊", "̋", "̌"
COMMA_BELOW, CEDILLA, OGONEK = "̦", "̧", "̨"

# spacing accents and the combining mark each one shows
SPACING_ACCENTS = {
    "´": ACUTE,
    "`": GRAVE,
    "ˆ": CIRCUMFLEX,
    "ˇ": CARON,
    "˜": TILDE,
    "~": TILDE,
    "^": CIRCUMFLEX,
    "¨": DIERESIS,
    "˙": DOT_ABOVE,
    "˚": RING,
    "˘": BREVE,
    "¯": MACRON,
    "˝": DOUBLE_ACUTE,
    "¸": CEDILLA,
    "˛": OGONEK,
}
# accents that stand over the letter
ACCENTS_OVER = {
    ACUTE,
    GRAVE,
    CIRCUMFLEX,
    CARON,
    TILDE,
    DIERESIS,
    DOT_ABOVE,
    RING,
    BREVE,
    MACRON,
    DOUBLE_ACUTE,
}
# Latvian letters write their "cedilla" as a comma (ģ: a turned comma above)
LATVIAN = set("GgKkLlNnRr")
# ď ľ Ľ ť: the caron is drawn as an apostrophe after the letter
APOSTROPHE_CARON = set("dlLt")
CARON_APOSTROPHE = 0.75  # its size, × that of ’ (a full-size one sat far out in the Bold)
# Accents Rajdhani places apart from the same accent on other letters: the
# new accent takes its height from the letter named. (Ĩ in the Regular: the
# tilde almost touches the I; İ: the dot sits closer than on Ė Ż; ŭ: the
# breve sits lower than on ă ŏ.)
ACCENT_HEIGHT_FROM = {"Ĩ": "Ñ", "İ": "Ė", "ŭ": "ŏ"}
# characters drawn with the comma; it leans left, so they get their own room
COMMA_LIKE = ",;‚„’‘”“"


def _cut_box(x0, y0, x1, y1, cut=0) -> Contour:
    """Rectangle with 45° corner cuts of `cut` (at most 1/2.2 of a side)."""
    c = max(0, min(cut, (x1 - x0) / 2.2, (y1 - y0) / 2.2))
    if c < 1:
        return make_clockwise([(x0, y0), (x0, y1), (x1, y1), (x1, y0)])
    return make_clockwise(
        [
            (x0, y0 + c),
            (x0, y1 - c),
            (x0 + c, y1),
            (x1 - c, y1),
            (x1, y1 - c),
            (x1, y0 + c),
            (x1 - c, y0),
            (x0 + c, y0),
        ]
    )


def _bar45(x_bottom, y0, y1, thickness, rising=True) -> Contour:
    """A 45° bar from y0 up to y1 with horizontal ends; x_bottom is the left
    end of its bottom edge, `thickness` its horizontal width."""
    h = y1 - y0
    d = h if rising else -h
    return make_clockwise(
        [
            (x_bottom, y0),
            (x_bottom + thickness, y0),
            (x_bottom + thickness + d, y1),
            (x_bottom + d, y1),
        ]
    )


def _merge(shape: Shape) -> Shape:
    return union([c for c in shape if len(c) >= 3])


def _overlaps(a: Box, b: Box) -> bool:
    return not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])


class MarkShapes:
    """The new accents and dots, measured from the font: the stroke follows
    the stem of l, the dots keep the width of Rajdhani's period."""

    def __init__(self, font: TTFont):
        self.glyph_set = font.getGlyphSet()
        self.cmap = font.getBestCmap()
        b = bbox(self.contours("l"))
        self.stem = b[2] - b[0]
        self.stroke = round(self.stem * 0.85)  # stroke of the accents
        self.stroke45 = round(self.stroke * SQRT2)  # its horizontal width along a 45° bar
        p = bbox(self.contours("."))
        self.dot_width, self.dot_height = p[2] - p[0], p[3] - p[1]  # Rajdhani's period
        self.cut = max(4, round(self.stem * 0.18))  # corner cut of dots and bars

    def contours(self, ch: str) -> Shape:
        return glyph_contours(self.glyph_set, self.cmap[ord(ch)])

    # ---- dots and commas ----

    def dot(self, cx, y0, y1=None) -> Contour:
        """A square dot centred on cx, standing on y0 (or centred between y0 and y1)."""
        w = h = self.dot_width
        if y1 is not None:
            cy = (y0 + y1) / 2
            y0 = cy - h / 2
        return _cut_box(cx - w / 2, y0, cx + w / 2, y0 + h, self.cut)

    def comma(self, x_right, y_top, y_bottom, size=1.0) -> Shape:
        """A comma (one 45° bar) whose ink ends at x_right, from y_top down
        towards y_bottom (short: at 45° a tall comma gets wide); `size`
        scales it (the apostrophe of ď ľ ť Ľ is smaller than ’)."""
        w = self.dot_width * size
        thickness = round(w * 0.85)
        h = min(y_top - y_bottom, round(w * 1.35))
        return [_bar45(x_right - thickness - h, y_top - h, y_top, thickness)]

    # ---- accents, each drawn in the box of the old one ----

    def acute(self, box: Box, rising=True) -> Shape:
        """Acute (rising) or grave: a 45° bar."""
        X0, Y0, X1, Y1 = box
        h = round((Y1 - Y0) * 0.8)
        width = h + self.stroke45
        cx = (X0 + X1) / 2
        if rising:
            return [_bar45(cx - width / 2, Y0, Y0 + h, self.stroke45, True)]
        return [_bar45(cx + width / 2 - self.stroke45, Y0, Y0 + h, self.stroke45, False)]

    def circumflex(self, box: Box, up=True) -> Shape:
        """Circumflex (a chevron, up) or caron (the same, upside down)."""
        X0, Y0, X1, Y1 = box
        h = round((Y1 - Y0) * 0.8)
        cx = (X0 + X1) / 2
        tw = self.stroke45
        left = _bar45(cx - h - tw / 2, Y0, Y0 + h, tw, True)
        right = _bar45(cx + h - tw / 2, Y0, Y0 + h, tw, False)
        shape = _merge([left, right])
        return shape if up else mirror_v(shape, Y0 + h / 2)

    def tilde(self, box: Box) -> Shape:
        """A sharp zigzag (/\\/) as wide as the old tilde (the ASCII ~ is wide)."""
        X0, Y0, X1, Y1 = box
        H, W = Y1 - Y0, X1 - X0
        t = self.stroke
        step = max(min((W - self.stroke45) / 3, H), t * 0.9)
        run = 3 * step
        x = (X0 + X1) / 2 - run / 2
        y = Y0 + self.stroke45 / 2
        pts = [(x, y), (x + step, y + step), (x + 2 * step, y), (x + 3 * step, y + step)]
        return [stroke(pts, t)]

    def dieresis(self, box: Box) -> Shape:
        X0, Y0, X1, Y1 = box
        return [self.dot(cx, Y0, Y1) for cx in (X0 + self.dot_width / 2, X1 - self.dot_width / 2)]

    def dot_above(self, box: Box) -> Shape:
        X0, Y0, X1, Y1 = box
        return [self.dot((X0 + X1) / 2, Y0, Y1)]

    def ring(self, box: Box) -> Shape:
        """An octagonal ring. In the heavy weights the stroke gets lighter,
        so the hole stays open (otherwise the ring reads as a dot)."""
        X0, Y0, X1, Y1 = box
        s = min(X1 - X0, Y1 - Y0)
        cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
        t = min(self.stroke * 0.85, s * 0.32)
        outer = _cut_box(cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2, s * 0.3)
        inner = _cut_box(
            cx - s / 2 + t,
            cy - s / 2 + t,
            cx + s / 2 - t,
            cy + s / 2 - t,
            max(2, s * 0.3 - t * 0.41),
        )
        return [outer, list(reversed(inner))]

    def breve(self, box: Box) -> Shape:
        """A squared cup. In the heavy weights the stroke gets lighter, so the
        cup stays open (otherwise it reads as a macron)."""
        X0, Y0, X1, Y1 = box
        h = Y1 - Y0
        t = min(self.stroke, h * 0.5)
        w = max(min(X1 - X0, h * 2.2), t * 3.4)
        cx = (X0 + X1) / 2
        x0, x1 = cx - w / 2 + t / 2, cx + w / 2 - t / 2
        y0, y1 = Y0 + t / 2, Y0 + max(h * 0.85, t * 1.6)
        cup = [(x0, y1), (x0, y0), (x1, y0), (x1, y1)]
        return [stroke(cup, t, chamfer=min(t * 0.9, (x1 - x0) / 3))]

    def macron(self, box: Box) -> Shape:
        return [_cut_box(*box, self.cut)]

    def double_acute(self, box: Box) -> Shape:
        X0, Y0, X1, Y1 = box
        h = round((Y1 - Y0) * 0.8)
        one = h + self.stroke45
        gap = round(self.stroke45 * 0.45)
        x = (X0 + X1) / 2 - (2 * one + gap) / 2
        return [
            _bar45(x, Y0, Y0 + h, self.stroke45),
            _bar45(x + one + gap, Y0, Y0 + h, self.stroke45),
        ]

    def cedilla(self, cx, y_top, y_bottom, t=None) -> Shape:
        """A stub down from the letter, then a 45° tail to the left (t thick:
        the accents' stroke, unless given)."""
        t = self.stroke if t is None else t
        ym = y_top - (y_top - y_bottom) * 0.35
        drop = ym - y_bottom - self.stroke / 2  # as long whatever its thickness
        return [stroke([(cx, y_top), (cx, ym), (cx - drop, ym - drop)], t)]

    def ogonek(self, x, y_top, y_bottom, t=None) -> Shape:
        """A stub down from the letter, then a 45° tail to the right (t thick:
        the accents' stroke, unless given)."""
        t = self.stroke if t is None else t
        ym = y_top - (y_top - y_bottom) * 0.4
        drop = ym - y_bottom - self.stroke / 2  # as long whatever its thickness
        return [stroke([(x, y_top), (x, ym), (x + drop, ym - drop)], t)]


def _write(font: TTFont, name: str, shape: Shape, advance: int | None = None):
    """Replace a glyph's outline (and keep its advance unless one is given)."""
    pen = TTGlyphPen(None)
    for c in shape:
        pen.moveTo((round(c[0][0]), round(c[0][1])))
        for x, y in c[1:]:
            pen.lineTo((round(x), round(y)))
        pen.closePath()
    glyph = pen.glyph()
    glyph.recalcBounds(font["glyf"])
    font["glyf"][name] = glyph
    if advance is None:
        advance = font["hmtx"][name][0]
    font["hmtx"][name] = (advance, getattr(glyph, "xMin", 0))  # lsb must match the new outline


# ---------- punctuation ----------


def _rajdhani_dot_shapes(m: MarkShapes) -> list[tuple[float, float]]:
    """(width, height) of Rajdhani's dots (period, i, ÷), to find them in
    other glyphs later."""
    shapes = [(m.dot_width, m.dot_height)]
    for ch in "i÷":
        for c in m.contours(ch):
            b = bbox([c])
            if b[3] - b[1] < 200 and b[2] - b[0] <= (b[3] - b[1]) * 1.2:  # dots, not ÷'s bar
                shapes.append((b[2] - b[0], b[3] - b[1]))
    return shapes


def _box_area(c: Contour) -> float:
    b = bbox([c])
    return (b[2] - b[0]) * (b[3] - b[1])


def _punctuation(m: MarkShapes) -> dict[str, Shape]:
    """New outlines for the punctuation that has dots, commas or curves."""
    return {**_dots_and_commas(m), **_dotted_marks(m), **_brackets(m)}


def _dots_and_commas(m: MarkShapes) -> dict[str, Shape]:
    """. , : ; … · and the quotes (all made of the dot and the comma)."""
    C = m.contours
    new = {}
    p = bbox(C("."))
    x0, x1 = p[0], p[2]
    cx_period = (x0 + x1) / 2
    period = [m.dot(cx_period, 0)]
    dot_top = bbox(period)[3]
    comma_bottom = bbox(C(","))[1] * 0.75
    comma = m.comma(x1, dot_top, comma_bottom)
    new["."] = period
    new[","] = comma
    upper_dot_y = bbox(C(":"))[3] - bbox(period)[3]
    new[":"] = [*period, m.dot(cx_period, upper_dot_y)]
    # the dot of ; sits over the top of its comma
    new[";"] = [*comma, m.dot(bbox(comma)[2] - round(m.dot_width * 0.85) / 2, upper_dot_y)]
    e = bbox(C("…"))
    gap = (e[2] - e[0] - 3 * m.dot_width) / 2
    new["…"] = [m.dot(e[0] + m.dot_width / 2 + k * (m.dot_width + gap), 0) for k in range(3)]
    mid = bbox(C("·"))
    new["·"] = [m.dot(cx_period - p[0] + mid[0], mid[1], mid[3])]

    # quotes: the comma, raised; the opening ones turned round
    q_box = bbox(C("’"))
    quote = m.comma(q_box[2], q_box[3], q_box[3] - (dot_top - comma_bottom))
    qb = bbox(quote)
    opening = rotate180(quote, (qb[0] + qb[2]) / 2, (qb[1] + qb[3]) / 2)
    sep = bbox(C("”"))[2] - q_box[2]  # distance between the two marks of a double quote
    low = move(comma, q_box[2] - x1, 0)
    new["’"] = quote
    new["‘"] = opening
    new["”"] = quote + move(quote, sep, 0)
    new["“"] = opening + move(opening, sep, 0)
    new["‚"] = low
    new["„"] = low + move(low, sep, 0)
    s = bbox(C("'"))
    new["'"] = [_cut_box(s[0], s[1], s[0] + m.dot_width * 0.9, s[3], m.cut)]
    d = bbox(C('"'))
    new['"'] = [
        _cut_box(d[0], d[1], d[0] + m.dot_width * 0.9, d[3], m.cut),
        _cut_box(d[2] - m.dot_width * 0.9, d[1], d[2], d[3], m.cut),
    ]
    return new


def _dotted_marks(m: MarkShapes) -> dict[str, Shape]:
    """! ? ¡ ¿ i j: the same outline with a new dot."""
    C = m.contours
    new = {}
    for ch in "!?¡¿":
        shape = C(ch)
        dot = min(shape, key=_box_area)
        b = bbox([dot])
        rest = [c for c in shape if c is not dot]
        if ch in "!?":
            new[ch] = [*rest, m.dot((b[0] + b[2]) / 2, b[1])]
        else:
            new[ch] = [*rest, m.dot((b[0] + b[2]) / 2, b[3] - m.dot_width)]
    # i, j: the dot
    for ch in "ij":
        shape = C(ch)
        top = max(shape, key=lambda c: bbox([c])[1])
        b = bbox([top])
        new[ch] = [c for c in shape if c is not top] + [m.dot((b[0] + b[2]) / 2, b[1], b[3])]
    return new


def _brackets(m: MarkShapes) -> dict[str, Shape]:
    """Guillemets (chevrons), the asterisk (three strokes), and parentheses
    and braces with 45° ends."""
    C = m.contours
    new = {}
    t = m.stroke
    # guillemets
    for ch, closing, double in (("‹", "›", False), ("«", "»", True)):
        b = bbox(C(ch))
        h = (b[3] - b[1]) / 2 - t * 0.6
        cy = (b[1] + b[3]) / 2

        def chevron(x, h=h, cy=cy):
            return stroke([(x + h, cy + h), (x, cy), (x + h, cy - h)], t)

        x = b[0] + t * 0.5
        shape = [chevron(x)]
        if double:
            shape.append(chevron(x + h + t * 1.1))
        new[ch] = shape
        new[closing] = mirror_h(shape, (b[0] + b[2]) / 2)
    # asterisk: three strokes
    b = bbox(C("*"))
    arm = (b[3] - b[1]) / 2
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    d = arm / SQRT2 * 0.95
    new["*"] = _merge(
        [
            stroke([(cx, cy - arm + t / 2), (cx, cy + arm - t / 2)], t),
            stroke([(cx - d, cy - d), (cx + d, cy + d)], t),
            stroke([(cx - d, cy + d), (cx + d, cy - d)], t),
        ]
    )
    # parentheses and braces with 45° ends
    b = bbox(C("("))
    xl, xr = b[0] + t / 2, b[2] - t / 2
    a = xr - xl
    paren = stroke(
        [(xr, b[3] - t / 2), (xl, b[3] - t / 2 - a), (xl, b[1] + t / 2 + a), (xr, b[1] + t / 2)],
        t,
    )
    new["("] = [paren]
    new[")"] = mirror_h([paren], (b[0] + b[2]) / 2)
    b = bbox(C("{"))
    xl, xr = b[0] + t / 2, b[2] - t / 2
    xm = (xl + xr) / 2
    a = xr - xm
    ym = (b[1] + b[3]) / 2
    brace = stroke(
        [
            (xr, b[3] - t / 2),
            (xm, b[3] - t / 2 - a),
            (xm, ym + a),
            (xl, ym),
            (xm, ym - a),
            (xm, b[1] + t / 2 + a),
            (xr, b[1] + t / 2),
        ],
        t,
    )
    new["{"] = [brace]
    new["}"] = mirror_h([brace], (b[0] + b[2]) / 2)
    return new


def _write_punctuation(font: TTFont, m: MarkShapes, new: dict[str, Shape]):
    hmtx = font["hmtx"]
    for ch, shape in new.items():
        name = m.cmap[ord(ch)]
        advance = None
        if ch in COMMA_LIKE:
            # a 45° comma leans left: give it its own room instead of letting
            # it run into the letter before
            old = bbox(m.contours(ch))
            lsb, rsb = old[0], hmtx[name][0] - old[2]
            b = bbox(shape)
            shape = move(shape, lsb - b[0], 0)
            advance = round(lsb + (b[2] - b[0]) + rsb)
        _write(font, name, shape, advance)


def _replace_stray_dots(font: TTFont, m: MarkShapes, done, dot_shapes):
    """Rajdhani's dots left in other glyphs (ĳ, ŀ, Ŀ, ÷…): a new dot in the
    same place. A dot is a contour of a dot's size that touches nothing."""
    glyph_set = font.getGlyphSet()
    for codepoint, name in m.cmap.items():
        if chr(codepoint) in done or chr(codepoint) in "ij":
            continue
        shape = glyph_contours(glyph_set, name)
        boxes = [bbox([c]) for c in shape]
        out, hit = [], False
        for k, c in enumerate(shape):
            b = boxes[k]
            w, h = b[2] - b[0], b[3] - b[1]
            alone = all(not _overlaps(o, b) for j, o in enumerate(boxes) if j != k)
            dot_sized = any(abs(w - sw) <= 4 and abs(h - sh) <= 6 for sw, sh in dot_shapes)
            if len(shape) > 1 and alone and dot_sized:
                out.append(m.dot((b[0] + b[2]) / 2, b[1], b[3]))
                hit = True
            else:
                out.append(c)
        if hit:
            _write(font, name, out)


# ---------- accents ----------


def _split_accent(glyph_set, cmap, codepoint, base):
    """Take a precomposed letter apart: (letter contours, accent contours,
    plain letter), or None if the plain letter is missing. The letter's
    contours are those of the plain letter (by box) or inside its box; the
    rest is the accent."""
    ch = chr(codepoint)
    plain_ch = base if ch == "İ" else {"i": "ı", "j": "ȷ"}.get(base, base)
    if ord(plain_ch) not in cmap:
        return None
    shape = glyph_contours(glyph_set, cmap[codepoint])
    plain = glyph_contours(glyph_set, cmap[ord(plain_ch)])
    plain_keys = {contour_key(c) for c in plain}
    pb = bbox(plain)

    def belongs(c, pad=15):
        b = bbox([c])
        inside = (
            b[0] >= pb[0] - pad
            and b[1] >= pb[1] - pad
            and b[2] <= pb[2] + pad
            and b[3] <= pb[3] + pad
        )
        if ch == "Ľ":  # its caron stands inside L's box, by the stem
            return contour_key(c) in plain_keys
        return contour_key(c) in plain_keys or inside

    return [c for c in shape if belongs(c)], [c for c in shape if not belongs(c)], plain


def _cedilla_or_ogonek(m: MarkShapes, mark, base, box, plain):
    """The new cedilla, ogonek or Latvian comma, and the letter contours to
    keep instead of the split ones (None: keep the split ones)."""
    if mark == CEDILLA and base in LATVIAN:
        if box and box[1] > 0:  # ģ: a turned comma above
            comma = m.comma(box[2], box[3], box[1])
            b = bbox(comma)
            return rotate180(comma, (b[0] + b[2]) / 2, (b[1] + b[3]) / 2), None
        return m.comma(box[2], box[3], box[1]), None
    # The mark was drawn into the letter: rebuild from the plain letter.
    b = bbox(plain)
    if mark == CEDILLA:
        x = (b[0] + b[2]) / 2
    else:
        x = b[2] - m.stem / 2 if base in "aAeEuU" else (b[0] + b[2]) / 2
        if base in "iIį":
            x = (b[0] + b[2]) / 2
    # Hanging from a stem (Ţ ţ ą į ų), the stub is as wide as the stem and
    # centred on it: a stroke of its own width left a ledge of a few units
    # on each side, in or out.
    t = None
    xs = crossings_h(plain, 1)
    stem = next(((a, b) for a, b in zip(xs[::2], xs[1::2], strict=False) if a <= x <= b), None)
    collar = []
    if base in "auUiIT" and stem is not None and stem[1] - stem[0] <= m.stroke * 1.6:
        # the stem's edges above its cut corners (at the baseline they are
        # narrower by the cuts)
        near = 3 * m.cut
        pts = [p for c in plain for p in c if 0 <= p[1] <= near]
        x0 = min((p[0] for p in pts if stem[0] - near <= p[0] <= stem[0]), default=stem[0])
        x1 = max((p[0] for p in pts if stem[1] <= p[0] <= stem[1] + near), default=stem[1])
        x, t = (x0 + x1) / 2, min(m.stroke, x1 - x0)
        if t < x1 - x0:  # a narrower stub: the stem narrows to it at 45°
            side = (x1 - x0 - t) / 2
            top = near + 2  # over the stem's cut corners
            collar = [
                make_clockwise(
                    [(x0, top), (x1, top), (x1, 0), (x1 - side, -side), (x0 + side, -side), (x0, 0)]
                )
            ]
    if mark == CEDILLA:
        new = m.cedilla(x, m.stroke * 0.6, -round(m.dot_height * 1.25), t)
    else:
        new = m.ogonek(x, m.stroke * 0.6, -round(m.dot_height * 1.0), t)
    return new + collar, plain


def _accent(m: MarkShapes, mark, base, box, letter) -> Shape | None:
    """The new accent drawn in the box of the old one (None: not one of ours)."""
    if mark == ACUTE:
        return m.acute(box, True)
    if mark == GRAVE:
        return m.acute(box, False)
    if mark == CIRCUMFLEX:
        return m.circumflex(box, True)
    if mark == CARON:
        if base not in APOSTROPHE_CARON:
            return m.circumflex(box, False)
        new = m.comma(box[2], box[3], box[1] + (box[3] - box[1]) * 0.15, CARON_APOSTROPHE)
        # the letter beside the apostrophe: its part at the apostrophe's
        # height (L's foot and t's bar run on under it)
        right = max(x for c in letter for x, y in c if base not in "Lt" or y > box[1])
        push = right + m.stem * 0.35 - bbox(new)[0]
        return move(new, push, 0) if push > 0 else new  # the tail must not run into the letter
    simple = {
        TILDE: m.tilde,
        DIERESIS: m.dieresis,
        DOT_ABOVE: m.dot_above,
        RING: m.ring,
        BREVE: m.breve,
        MACRON: m.macron,
        DOUBLE_ACUTE: m.double_acute,
    }
    if mark in simple:
        return simple[mark](box)
    if mark == COMMA_BELOW:
        return m.comma(box[2], box[3], box[1])
    return None


def _redraw_spacing_accent(font: TTFont, m: MarkShapes, name, mark, shape):
    """Redraw a spacing accent (´ ^ ¸…), centred in its advance. The new
    accent is often wider than Rajdhani's: then the advance grows so the
    accent keeps Rajdhani's side bearings and never reaches into the letters
    beside it (the advance never shrinks)."""
    if mark in (CEDILLA, OGONEK):
        b = bbox(shape)
        if mark == CEDILLA:
            new = m.cedilla((b[0] + b[2]) / 2, b[3], b[1])
        else:
            new = m.ogonek(b[0] + m.stroke / 2, b[3], b[1])
    elif shape:
        box = bbox(shape)
        new = _accent(m, mark, None, box, [])
        if name == m.cmap[ord("^")] and new is not None:
            # the ASCII caret is a character of its own (code, math): keep
            # Rajdhani's width and make the chevron lower instead
            h = (box[2] - box[0] - m.stroke45) / 2 / 0.8
            cy = (box[1] + box[3]) / 2
            new = m.circumflex((box[0], cy - h / 2, box[2], cy + h / 2), True)
    else:
        return
    if new is None:
        return
    old, advance = bbox(shape), font["hmtx"][name][0]
    b = bbox(new)
    width = b[2] - b[0]
    advance = max(advance, round(old[0] + width + advance - old[2]))
    new = move(new, round((advance - width) / 2) - b[0], 0)
    _write(font, name, _merge(new), advance)


def _over_ascender(accent: Shape, letter: Shape, gap: float) -> Shape:
    """An accent drawn in Rajdhani's place beside an ascender (ĥ) is wider
    than Rajdhani's and runs into the stem: lift it over the letter, centred,
    as far above the ascender as accents stand above the x-height."""
    a, b = bbox(accent), bbox(letter)
    if a[1] >= b[3]:
        return accent
    return move(accent, (b[0] + b[2]) / 2 - (a[0] + a[2]) / 2, b[3] + gap - a[1])


def _dotless_i_like_i(font: TTFont, m: MarkShapes):
    """Rajdhani's ı is a few units wider than i and its stem stands apart:
    make it exactly the stem of i, with the advance of i (ı ĩ and Turkish
    text then space like i)."""
    i, dotless = m.cmap[ord("i")], m.cmap[ord("ı")]
    xh = bbox(m.contours("x"))[3]
    stem = [c for c in m.contours("i") if bbox([c])[1] < xh / 2]
    _write(font, dotless, stem, font["hmtx"][i][0])


def _redraw_accents(font: TTFont, m: MarkShapes):
    glyph_set = font.getGlyphSet()
    # Rajdhani's accent boxes for ACCENT_HEIGHT_FROM, read before any redraw
    ref_boxes = {
        ch: bbox(
            _split_accent(glyph_set, m.cmap, ord(ref), unicodedata.normalize("NFD", ref)[0])[1]
        )
        for ch, ref in ACCENT_HEIGHT_FROM.items()
    }
    # how far Rajdhani's accents stand above the letter (á over a)
    gap = bbox(_split_accent(glyph_set, m.cmap, ord("á"), "a")[1])[1] - bbox(m.contours("a"))[3]
    for codepoint in sorted(m.cmap):
        ch = chr(codepoint)
        name = m.cmap[codepoint]
        if ch in SPACING_ACCENTS:
            shape = glyph_contours(glyph_set, name)
            _redraw_spacing_accent(font, m, name, SPACING_ACCENTS[ch], shape)
            continue
        decomposed = unicodedata.normalize("NFD", ch)
        latin = 0x00C0 <= codepoint < 0x0250 or 0x1E00 <= codepoint < 0x1F00
        if len(decomposed) < 2 or not latin:
            continue
        base, mark = decomposed[0], decomposed[1]
        split = _split_accent(glyph_set, m.cmap, codepoint, base)
        if split is None:
            continue
        letter, accent, plain = split
        if base in "ij":
            letter = plain  # the stem of ı ȷ exactly (Rajdhani's ĩ sits apart)
        box = bbox(accent) if accent else None
        if box and ch in ref_boxes:
            box = (box[0], ref_boxes[ch][1], box[2], ref_boxes[ch][3])
        rebuilt = False
        if mark in (CEDILLA, OGONEK):
            new, rebuilt_letter = _cedilla_or_ogonek(m, mark, base, box, plain)
            if rebuilt_letter is not None:
                letter, rebuilt = rebuilt_letter, len(rebuilt_letter) > 0
        elif accent:
            new = _accent(m, mark, base, box, letter)
        else:
            new = None
        if new is None:
            continue
        if mark in ACCENTS_OVER and letter and base not in APOSTROPHE_CARON:
            new = _over_ascender(new, letter, gap)
        # The letter's own contours stay exactly as they were (other steps
        # find the accent by comparing with the plain letter), unless the
        # accent touches them or the letter was rebuilt.
        touches = letter and _overlaps(bbox(new), bbox(letter))
        advance = None
        if mark == CARON and base in APOSTROPHE_CARON:
            # ď ľ ť Ľ: the apostrophe stands right of the letter; the advance
            # grows to hold it, with the plain letter's right sidebearing
            # (in the Bold it ran up to 215 units into the next letter)
            plain_name = m.cmap[ord(base)]
            rsb = font["hmtx"][plain_name][0] - bbox(plain)[2]
            advance = max(font["hmtx"][name][0], round(bbox(new)[2] + rsb))
        if rebuilt or touches:
            _write(font, name, _merge(letter + new), advance)
        else:
            _write(font, name, letter + _merge(new), advance)


def redraw_marks(font: TTFont):
    """Redraw punctuation, Rajdhani's stray dots and every accent."""
    m = MarkShapes(font)
    dot_shapes = _rajdhani_dot_shapes(m)
    punctuation = _punctuation(m)
    _write_punctuation(font, m, punctuation)
    _replace_stray_dots(font, m, punctuation, dot_shapes)
    _dotless_i_like_i(font, m)
    _redraw_accents(font, m)
