"""Latin characters, punctuation and symbols that Rajdhani does not have,
built from the font's own parts: the rest of Latin-1 and Latin Extended-A,
superiors, inferiors and fractions, some punctuation, arrows, math signs and
currencies.

The glyphs are added in a fixed order: it is the order they get in the font.
"""

from fontTools.ttLib import TTFont

from .geometry import (
    Shape,
    area,
    bar,
    bbox,
    crossings_h,
    crossings_v,
    embolden,
    embolden_xy,
    intersect,
    make_clockwise,
    mirror_h,
    mirror_v,
    move,
    polyline,
    rect,
    rotate,
    scale,
    scale_xy,
    slant,
    square_ring,
    stroke,
    subtract,
    union,
)
from .glyphs import GlyphReader, NewGlyphs, extra_contours

SIDEBEARING = 40  # left and right sidebearing of the new glyphs
SMALL_SCALE = 0.62  # superiors, inferiors and ordinals
OPENING = 0.25  # narrowest opening of a superior or inferior figure, × stem

SUPERIORS = {0x2070: "0", 0xB9: "1", 0xB2: "2", 0xB3: "3"} | {
    0x2074 + i: str(4 + i) for i in range(6)
}
FRACTIONS = {
    0xBC: ("1", "4"),
    0xBD: ("1", "2"),
    0xBE: ("3", "4"),
    0x2153: ("1", "3"),
    0x2154: ("2", "3"),
    0x215B: ("1", "8"),
    0x215C: ("3", "8"),
    0x215D: ("5", "8"),
    0x215E: ("7", "8"),
}
# new letter = base letter + the accent taken from (accented, plain)
ACCENTED = [
    (0x108, "C", "Ê", "E"),
    (0x109, "c", "ê", "e"),
    (0x124, "H", "Ê", "E"),
    (0x129, "ı", "ñ", "n"),  # Rajdhani's narrow ĩ tilde crosses itself once chamfered
    (0x21A, "T", "Ș", "S"),
    (0x21B, "t", "ș", "s"),
]
DIGRAPHS = {
    0x1C4: "DŽ",
    0x1C5: "Dž",
    0x1C6: "dž",
    0x1C7: "LJ",
    0x1C8: "Lj",
    0x1C9: "lj",
    0x1CA: "NJ",
    0x1CB: "Nj",
    0x1CC: "nj",
}


def uni_name(codepoint: int) -> str:
    return f"uni{codepoint:04X}"


def _holes(shape: Shape) -> int:
    """How many counters (closed holes) the shape has once merged."""
    return sum(1 for c in union(shape) if area(c) > 0)


def _dilated(shape: Shape, d: float) -> Shape:
    """The shape grown d in every direction (copies moved around it): an
    opening narrower than 2d closes into a counter."""
    return [c for dx in (-d, 0, d) for dy in (-d, 0, d) for c in move(shape, dx, dy)]


class _Latin:
    """The measurements every new glyph is built from."""

    def __init__(self, font: TTFont):
        self.font = font
        self.read = GlyphReader(font)
        self.new = NewGlyphs()
        C = self.read.contours
        self.stem = self.read.stem
        self.cap = self.read.cap_height
        self.xh = self.read.x_height
        self.desc = self.read.descender
        minus = bbox(C("−"))
        self.math_axis = (minus[1] + minus[3]) / 2
        self.thin = minus[3] - minus[1]  # the bar of − (for arrows, currencies)
        self.bar = round(self.stem * 0.8)  # the bar under ª and º
        self.cut = max(4, round(self.stem * 0.12))  # small corner cut

    # ---- helpers ----

    def add(self, codepoint: int, shape: Shape, advance: int | None = None):
        """Add a glyph with the standard sidebearings (or a given advance)."""
        b = bbox(shape)
        shape = move(shape, SIDEBEARING - b[0], 0)
        width = advance or round(b[2] - b[0] + 2 * SIDEBEARING)
        self.new.add(uni_name(codepoint), shape, width, codepoint)

    def alias(self, codepoint: int, ch: str):
        """Point a character at the glyph of another one."""
        self.new.map(codepoint, self.read.name(ch))

    def shrunk(self, ch: str, top=None, base=None) -> Shape:
        """A small version of a character (superiors, ordinals…): scaled, then
        thickened back to the stem, with its top at `top` or its bottom at
        `base`."""
        shape = self.read.contours(ch)
        b = bbox(shape)
        small = scale(shape, SMALL_SCALE, b[0], 0)
        d = self.stem * (1 - SMALL_SCALE) / 2
        # Thickening must not close an opening (the 3 of ³ ⅜ in the Bold read
        # as 8): while an opening is narrower than OPENING × stem, the
        # horizontal strokes thicken less.
        holes = _holes(shape)
        gap = self.stem * OPENING / 2
        shape, k = embolden(small, d), 1.0
        height = b[3] - b[1]
        while _holes(_dilated(shape, gap)) > holes and k > 0:
            k = round(k - 0.1, 1)
            # taller by what the strokes no longer add, so every figure keeps one height
            sy = SMALL_SCALE + 2 * d * (1 - k) / height
            shape = embolden_xy(
                scale_xy(self.read.contours(ch), SMALL_SCALE, sy, b[0], 0), d, d * k
            )
        b = bbox(shape)
        dy = (top - b[3]) if top is not None else (base - b[1])
        return move(shape, -b[0], dy)

    # ---- the characters, in the order they are added ----

    def onto_cap_height(self):
        """Rajdhani's % ‰ ∂ rise 1 to 5 units above the cap height, and in the
        SemiBold and Bold the slash of Ø Ǿ pokes 2 to 7 units out: the letter
        (not an accent over it) is squeezed between the baseline and the cap
        height, like every other character."""
        cap = self.cap
        for ch in "%‰∂ØǾ":
            shape = self.read.contours(ch)
            body = [c for c in shape if bbox([c])[1] < cap]
            low, high = min(bbox(body)[1], 0), bbox(body)[3]
            if (low, high) == (0, cap) or high < cap:
                continue
            k = cap / (high - low)
            squeezed = [
                [(x, (y - low) * k) for x, y in c] if bbox([c])[1] < cap else c for c in shape
            ]
            self.new.add(self.read.name(ch), squeezed, self.read.advance(ch))

    def superiors_inferiors_fractions(self):
        for codepoint, digit in SUPERIORS.items():
            self.add(codepoint, self.shrunk(digit, top=self.cap))
        for i in range(10):
            self.add(0x2080 + i, self.shrunk(str(i), base=self.desc + 10))
        for codepoint, letter in ((0xAA, "a"), (0xBA, "o")):  # ª º: underlined
            shape = self.shrunk(letter, top=self.cap)
            b = bbox(shape)
            t = self.bar
            shape.append(bar(b[0], b[1] - t * 0.9 - t, b[2], b[1] - t * 0.9, self.cut))
            self.add(codepoint, shape)
        slash = self.read.contours("⁄")
        bs = bbox(slash)
        overlap = (bs[2] - bs[0]) * 0.28  # how far the slash runs under each figure
        for codepoint, (numerator, denominator) in FRACTIONS.items():
            num = self.shrunk(numerator, top=self.cap)
            den = self.shrunk(denominator, base=0)
            x = bbox(num)[2] - overlap
            sl = move(slash, x - bs[0], 0)
            den = move(den, bbox(sl)[2] - overlap, 0)
            self.add(codepoint, num + sl + den)

    def symbols(self):
        C, stem, cut = self.read.contours, self.stem, self.cut
        # µ: u with a stem down to the descender. The stem runs up into u's
        # left stem (over the cut corner), so their edges are one straight line
        # (ending at the corner, its chamfered top left a notch).
        shape = C("u")
        b = bbox(shape)
        shape.append(rect(b[0], self.desc, b[0] + stem, (b[1] + b[3]) / 2, bl=cut, br=cut))
        self.add(0xB5, shape, self.read.advance("u"))
        # ¬: − with a tick down at the right
        shape = C("−")
        b = bbox(shape)
        shape.append(bar(b[2] - stem, b[1] - (b[2] - b[0]) * 0.32, b[2], b[3], cut))
        self.add(0xAC, shape, self.read.advance("−"))
        # ¤: a square ring with four short diagonal arms
        size = self.cap * 0.5
        x0, y0 = 60, self.math_axis - size / 2
        # The ring stays a ring in the Bold: it is at most a quarter of its size
        # thick, and the arms start at its corners (reaching in further, they
        # filled the hole).
        ring = min(stem * 0.9, size * 0.25)
        shape = square_ring(x0, y0, x0 + size, y0 + size, ring, ring)
        k = stem * 1.3
        for cx, cy, sx, sy in (
            (x0, y0, -1, -1),
            (x0 + size, y0, 1, -1),
            (x0, y0 + size, -1, 1),
            (x0 + size, y0 + size, 1, 1),
        ):
            inside = min(stem * 1.2, ring * 1.1)
            arm = [
                (cx - sx * inside, cy - sy * inside),
                (cx + sx * k * 0.7, cy + sy * k * 0.7),
            ]
            shape += polyline(arm, stem * 0.9)
        self.add(0xA4, shape)
        self.alias(0xAD, "-")  # soft hyphen

    def letters(self):
        C, read = self.read.contours, self.read
        # accented letters, with the accent copied from a letter that has it
        for codepoint, base, accented, plain in ACCENTED:
            accent = extra_contours(C(accented), C(plain))
            pb = bbox(C(plain))
            base_box = bbox(C(base))
            dx = (base_box[0] + base_box[2]) / 2 - (pb[0] + pb[2]) / 2
            self.new.add(
                uni_name(codepoint), C(base) + move(accent, dx, 0), read.advance(base), codepoint
            )
        # ȷ: j without its dot
        dotless = [c for c in C("j") if bbox([c])[1] < self.xh * 0.5]
        self.new.add("uni0237", dotless, read.advance("j"), 0x237)
        # ĸ (kra): K at the x-height, thickened back. Thickening also grows the
        # letter by d at the top and the bottom, so it is scaled to the x-height
        # less 2d first, then moved up by d: it sits on the baseline and ends at
        # the x-height.
        d = self.stem * (1 - self.xh / self.cap) / 4
        scale_y = (self.xh - 2 * d) / self.cap
        shape = [[(x, y * scale_y) for x, y in c] for c in C("K")]
        self.add(0x138, move(embolden(shape, d), 0, d))
        # ŉ: apostrophe + n
        quote = C("’")
        n = move(C("n"), bbox(quote)[2] + 20 - bbox(C("n"))[0], 0)
        self.add(0x149, quote + n)
        # ſ (long s): f without its crossbar
        fb = bbox(C("f"))
        crossbar = [bar(fb[0] - 10, 450, 120, 516, 0), bar(171, 450, fb[2] + 10, 516, 0)]
        long_s = subtract(C("f"), crossbar)
        if long_s:
            self.new.add("longs", long_s, read.advance("f"), 0x17F)
        # digraphs (DŽ, Lj…): the two letters side by side
        for codepoint, (a, b) in DIGRAPHS.items():
            shape = C(a) + move(C(b), read.advance(a), 0)
            width = read.advance(a) + read.advance(b)
            self.new.add(uni_name(codepoint), shape, width, codepoint)

    def punctuation(self):
        C, stem = self.read.contours, self.stem
        self.alias(0x2010, "-")  # hyphen
        self.alias(0x2011, "-")  # non-breaking hyphen
        self.alias(0x2012, "–")  # figure dash
        self.alias(0x2015, "—")  # horizontal bar
        prime = slant(C("'"), 0.28, bbox(C("'"))[1])
        self.add(0x2032, prime)
        b = bbox(prime)
        self.add(0x2033, prime + move(prime, b[2] - b[0] + stem * 0.6, 0))
        for codepoint, ch in ((0x201B, "’"), (0x201F, "”")):  # reversed quotes
            shape = C(ch)
            b = bbox(shape)
            self.add(codepoint, mirror_h(shape, (b[0] + b[2]) / 2))
        # ‽ interrobang: ? with the stem of ! running up through its hook.
        # The hook is widened right of the stem, so the counter beside the
        # stem stays open in the Bold (? and ! laid on each other made a blot).
        q = C("?")
        hook = max(q, key=lambda c: max(y for _, y in c))
        dot = [c for c in q if c is not hook]
        y_stem = min(y for _, y in hook) + stem * 0.25 + 3  # off the chamfer levels
        x0, x1 = crossings_h([hook], y_stem)[:2]
        wider = stem * 0.9
        hook = [(x + wider if x > x1 + 1 else x, y) for x, y in hook]
        top = max(y for _, y in hook)
        inner_top = max(y for y in crossings_v([hook], (x0 + x1) / 2) if y < top - 1)
        bang = rect(x0, y_stem, x1, inner_top + 1)
        self.add(0x203D, union([hook, bang]) + dot)

    def arrows(self):
        length, head = 520, 150
        y = self.math_axis
        shaft = bar(0, y - self.thin / 2, length - head * 0.6, y + self.thin / 2, 0)
        tip = make_clockwise(
            [(length - head, y + head * 0.75), (length, y), (length - head, y - head * 0.75)]
        )
        arrow = [shaft, tip]
        for codepoint, angle in ((0x2192, 0), (0x2191, 90), (0x2190, 180), (0x2193, 270)):
            self.add(codepoint, rotate(arrow, angle, length / 2, y))
        # ↗ ↖ ↙ ↘: the same arrow at 45°
        for codepoint, angle in ((0x2197, 45), (0x2196, 135), (0x2199, 225), (0x2198, 315)):
            self.add(codepoint, rotate(arrow, angle, length / 2, y))
        # ↔ ↕: a tip at both ends
        both = [
            bar(head * 0.6, y - self.thin / 2, length - head * 0.6, y + self.thin / 2, 0),
            tip,
            rotate([tip], 180, length / 2, y)[0],
        ]
        self.add(0x2194, both)
        self.add(0x2195, rotate(both, 90, length / 2, y))
        # ⇒ ⇑ ⇐ ⇓ ⇔ ⇕: two shafts, a little lighter than →, ending inside a
        # tip wide enough to cover them (no corner of a shaft pokes out of it)
        t2 = self.thin * 0.7
        gap = t2 * 1.35  # from the axis to the centre of each shaft
        outer = gap + t2 / 2
        half = outer + max(head * 0.3, t2 * 0.8)
        tip_length = half * 1.15
        # the tip is as wide as the shafts at `inside` from its point; the
        # shafts stop halfway between there and the tip's back
        inside = tip_length * outer / half
        reach = (inside + tip_length) / 2

        def tip_at(x_point, direction):
            back = x_point - direction * tip_length
            return make_clockwise([(back, y + half), (x_point, y), (back, y - half)])

        def shafts(x0, x1):
            return [bar(x0, c - t2 / 2, x1, c + t2 / 2, 0) for c in (y + gap, y - gap)]

        double = [*shafts(0, length - reach), tip_at(length, 1)]
        for codepoint, angle in ((0x21D2, 0), (0x21D1, 90), (0x21D0, 180), (0x21D3, 270)):
            self.add(codepoint, rotate(double, angle, length / 2, y))
        # ⇔ ⇕: long enough for the shafts to show between the two tips
        long = max(length, 2 * tip_length + 2 * t2)
        double_both = [*shafts(reach, long - reach), tip_at(long, 1), tip_at(0, -1)]
        self.add(0x21D4, double_both)
        self.add(0x21D5, rotate(double_both, 90, long / 2, y))
        # ↵ return: down from the top right, then left to the tip; the corner
        # cut at 45°
        top = y + head * 2
        self.add(
            0x21B5,
            [
                stroke([(length, top), (length, y), (head * 0.6, y)], self.thin, self.thin * 0.6),
                rotate([tip], 180, length / 2, y)[0],
            ],
        )

    def math(self):
        stem, cap, axis = self.stem, self.cap, self.math_axis
        # ∞: two square rings
        size = cap * 0.42
        y0 = axis - size / 2
        self.add(
            0x221E,
            square_ring(0, y0, size, y0 + size, stem * 0.9, size * 0.3)
            + square_ring(
                size - stem * 0.9, y0, 2 * size - stem * 0.9, y0 + size, stem * 0.9, size * 0.3
            ),
        )
        root = [(0, axis), (90, axis + 40), (210, 0 + stem / 2), (330, cap + 40), (470, cap + 40)]
        self.add(0x221A, polyline(root, stem))
        sigma = [
            (400, cap - stem / 2),
            (40, cap - stem / 2),
            (250, cap / 2),
            (40, stem / 2),
            (400, stem / 2),
        ]
        self.add(0x2211, polyline(sigma, stem))
        self.add(
            0x220F,
            [
                bar(0, cap - stem, 420, cap, self.cut),
                bar(50, 0, 50 + stem, cap, self.cut),
                bar(370 - stem, 0, 370, cap, self.cut),
            ],
        )
        self.logic_and_sets()
        # Greek Ω and Δ are the same glyphs as the Ohm and Increment signs
        self.new.map(0x3A9, self.read.cmap[0x2126])
        self.new.map(0x394, self.read.cmap[0x2206])
        # №: N and a small underlined o
        o = self.shrunk("o", top=cap)
        bo = bbox(o)
        o.append(bar(bo[0], bo[1] - self.bar * 1.9, bo[2], bo[1] - self.bar * 0.9, self.cut))
        n = self.read.contours("N")
        self.add(0x2116, n + move(o, bbox(n)[2] + 40, 0))

    def logic_and_sets(self):
        """Signs of logic, sets and calculus, on the math axis, drawn with the
        bar of − and corners cut at 45°."""
        C, axis, t, cut, cap = self.read.contours, self.math_axis, self.thin, self.cut, self.cap
        s = 170  # half the height of < and >
        w = 2 * s  # square signs
        top, low = axis + s, axis - s
        corner = t * 0.9

        def line(*pts):
            return [stroke(list(pts), t, corner)]

        elem = [
            *line((w, top), (0, top), (0, low), (w, low)),
            bar(0, axis - t / 2, w * 0.8, axis + t / 2, 0),
        ]
        self.add(0x2208, elem)  # ∈
        slash = line((w * 0.78, top + s * 0.3), (w * 0.22, low - s * 0.3))
        self.add(0x2209, elem + slash)  # ∉
        self.add(0x220B, mirror_h(elem, w / 2))  # ∋
        subset = line((w, top), (0, top), (0, low), (w, low))
        self.add(0x2282, subset)  # ⊂
        self.add(0x2283, mirror_h(subset, w / 2))  # ⊃
        lift = t + max(t * 0.9, s * 0.25)  # room between ⊂ and the bar under it
        small = line((w, top), (0, top), (0, low + lift), (w, low + lift))
        under = bar(0, low - t / 2, w, low + t / 2, 0)
        self.add(0x2286, [*small, under])  # ⊆
        self.add(0x2287, [*mirror_h(small, w / 2), under])  # ⊇
        cap_ = line((0, low), (0, top), (w, top), (w, low))
        self.add(0x2229, cap_)  # ∩
        self.add(0x222A, mirror_v(cap_, axis))  # ∪
        wedge = line((0, low), (w / 2, top), (w, low))
        self.add(0x2227, wedge)  # ∧
        self.add(0x2228, mirror_v(wedge, axis))  # ∨
        step = max(s * 0.55, t * 1.8)
        bar_t = min(t, step * 0.55)
        three = (axis - step, axis, axis + step)
        self.add(0x2261, [bar(0, y - bar_t / 2, w, y + bar_t / 2, cut) for y in three])  # ≡
        perp = [bar(0, low, w, low + t, cut), bar(w / 2 - t / 2, low, w / 2 + t / 2, top, cut)]
        self.add(0x22A5, perp)  # ⊥
        self.add(  # ∥
            0x2225,
            [
                bar(x - t / 2, low - s * 0.2, x + t / 2, top + s * 0.2, cut)
                for x in (w * 0.3, w * 0.7)
            ],
        )
        self.add(0x2220, line((w * 0.95, top), (w * 0.95 - (top - low), low), (w, low)))  # ∠
        chevron = line((s * 0.9, top - s * 0.2), (0, axis), (s * 0.9, low + s * 0.2))
        step2 = max(s * 0.75, t * 2.4)  # the two chevrons stay apart in the Bold
        pair = chevron + move(chevron, step2, 0)
        self.add(0x226A, pair)  # ≪
        self.add(0x226B, mirror_h(pair, (s * 0.9 + step2) / 2))  # ≫
        r = max(s, t * 2.1)  # big enough to stay open in the Bold
        ring = square_ring(0, axis - r, 2 * r, axis + r, t * 0.85, 0)  # square, as a box
        box = [rect(0, axis - r, 2 * r, axis + r)]
        inner = t * 0.7
        plus = [
            bar(0, axis - inner / 2, 2 * r, axis + inner / 2, 0),
            bar(r - inner / 2, axis - r, r + inner / 2, axis + r, 0),
        ]
        self.add(0x2295, ring + plus)  # ⊕
        diagonals = polyline([(0, axis - r), (2 * r, axis + r)], inner)
        diagonals += polyline([(0, axis + r), (2 * r, axis - r)], inner)
        self.add(0x2297, ring + intersect(diagonals, box))  # ⊗
        rs = max(s * 0.5, t * 1.5)
        small_ring = square_ring(w / 2 - rs, axis - rs, w / 2 + rs, axis + rs, t * 0.75, cut)
        self.add(0x2218, small_ring)  # ∘
        self.add(0x2213, mirror_v(C("±"), axis))  # ∓
        star = C("*")
        sb = bbox(star)
        self.add(0x2217, move(star, 0, axis - (sb[1] + sb[3]) / 2))  # ∗
        self.alias(0x2219, "·")  # ∙ bullet operator
        self.alias(0x22C5, "·")  # ⋅ dot operator
        self.alias(0x223C, "~")  # ∼ tilde operator
        self.alias(0x2205, "Ø")  # ∅ empty set
        dot = C(".")
        db = bbox(dot)
        dw = db[2] - db[0]
        dot = move(dot, -db[0], -db[1])

        def dots(points):
            return [move(dot, x, y)[0] for x, y in points]

        spread = dw * 1.25
        self.add(
            0x2234, dots([(0, axis - s), (2 * spread, axis - s), (spread, axis - s + 2 * spread)])
        )  # ∴
        self.add(
            0x2235,
            dots(
                [
                    (0, axis - s + 2 * spread),
                    (2 * spread, axis - s + 2 * spread),
                    (spread, axis - s),
                ]
            ),
        )  # ∵
        # ∀ ∃ ∇: A, E and ∆ turned over
        self.add(0x2200, mirror_v(C("A"), cap / 2))
        self.add(0x2203, mirror_h(C("E"), bbox(C("E"))[2] / 2))
        self.add(0x2207, mirror_v(C("∆"), cap / 2))
        # ∫: a stem from the descender to the ascender, hooked both ways
        stem, hook = self.stem * 0.85, 120
        asc, desc = self.read.ascender, self.desc
        self.add(
            0x222B,
            [
                stroke(
                    [
                        (hook * 2, asc - stem / 2),
                        (hook, asc - stem / 2),
                        (hook, desc + stem / 2),
                        (0, desc + stem / 2),
                    ],
                    stem,
                    stem * 0.9,
                )
            ],
        )

    def currencies(self):
        cap, thin, cut, stem = self.cap, self.thin, self.cut, self.stem

        def currency(codepoint, letter, strokes):
            shape = self.read.contours(letter)
            self.add(codepoint, shape + strokes(bbox(shape)))

        def width(b):
            return b[2] - b[0]

        # Two bars across a letter (₦ ₩ ₴): a little lighter than −, as far
        # apart as they are thick and a half, reaching a little past the letter.
        bar_t = min(thin * 0.8, stem * 0.5)  # light enough to leave the Bold's counters open
        bar_gap = max(bar_t * 1.3, cap * 0.09)
        overhang = stem * 0.35

        def two_bars(b, centre):
            return [
                bar(b[0] - overhang, y - bar_t / 2, b[2] + overhang, y + bar_t / 2, bar_t * 0.3)
                for y in (centre - (bar_gap + bar_t) / 2, centre + (bar_gap + bar_t) / 2)
            ]

        def no_slivers(shape):
            """The letter and its bars as one outline, without the slivers of
            counter left where a bar crosses a stroke at a slant."""
            merged = union(shape)
            outer = max(merged, key=lambda c: abs(area(c)))
            small = (bar_t * 0.6) ** 2  # only the slivers, not the gaps
            return [
                c for c in merged if (area(c) < 0) == (area(outer) < 0) or abs(area(c)) >= small
            ]

        def barred(codepoint, letter, strokes):
            shape = self.read.contours(letter)
            self.add(codepoint, no_slivers(shape + strokes(bbox(shape), shape)))

        def slanted(x0, y0, x1, y1, t):
            """A steep stroke from (x0, y0) up to (x1, y1), its ends level."""
            return make_clockwise(
                [(x0 - t / 2, y0), (x0 + t / 2, y0), (x1 + t / 2, y1), (x1 - t / 2, y1)]
            )

        def rising(x0, y0, x1, y1, t):
            """A shallow stroke from (x0, y0) up to (x1, y1), its ends upright."""
            return make_clockwise(
                [(x0, y0 - t / 2), (x1, y1 - t / 2), (x1, y1 + t / 2), (x0, y0 + t / 2)]
            )

        currency(  # ₽ ruble: P with a bar across the stem
            0x20BD,
            "P",
            lambda b: [
                bar(b[0] - width(b) * 0.25, cap * 0.2, b[0] + width(b) * 0.6, cap * 0.2 + thin, cut)
            ],
        )

        def peso(b, shape):
            """₱: the top stroke and the bowl's lower stroke of P, carried on
            to the left of the stem."""
            strokes = crossings_v(shape, b[0] + stem + 15)
            return [
                bar(b[0] - width(b) * 0.22, y0, b[0] + stem + 15, y1, 0)
                for y0, y1 in zip(strokes[::2], strokes[1::2], strict=True)
            ]

        barred(0x20B1, "P", peso)
        barred(0x20A9, "W", lambda b, _: two_bars(b, cap * 0.47))  # ₩ won

        def hryvnia(b, shape):
            """₴: S with a bar above and a bar below its middle stroke."""
            ys = crossings_v(shape, (b[0] + b[2]) / 2)
            spine = min(
                zip(ys[::2], ys[1::2], strict=True), key=lambda iv: abs(sum(iv) / 2 - cap / 2)
            )
            centre, half = sum(spine) / 2, (spine[1] - spine[0]) / 2
            d = half + bar_t / 2 + bar_t * 0.7
            return [
                bar(b[0] - overhang, y - bar_t / 2, b[2] + overhang, y + bar_t / 2, bar_t * 0.3)
                for y in (centre - d, centre + d)
            ]

        def hryvnia_opening(S, bars):
            """₴: in the heavy weights the bars ran into S's terminals and
            shut both openings (an 8 with bars). Where a terminal reaches a
            bar, it stops short of it (by `gap`): the upper one (right) above
            the upper bar, the lower one (left) below the lower bar."""
            b = bbox(S)
            gap = max(bar_t, stem * 0.35)
            (lo0, lo1), (hi0, hi1) = sorted((bbox([c])[1], bbox([c])[3]) for c in bars)
            # The cut stops at the bowl's inner edge (no step in the outline)
            # and takes the whole width of the terminal at that height.
            mid = (b[0] + b[2]) / 2
            ys = crossings_v(S, mid)
            cuts = []
            top = min(hi1 + gap, min((y for y in ys if y > hi1), default=hi1 + gap))
            upper = crossings_h(S, top - 1)
            if len(upper) >= 4:  # the terminal is the last stroke on the right
                cuts.append(rect(upper[-2] - 1, hi0 - 1, b[2] + 1, top))
            bottom = max(lo0 - gap, max((y for y in ys if y < lo0), default=lo0 - gap))
            lower = crossings_h(S, bottom + 1)
            if len(lower) >= 4:  # and the first on the left
                cuts.append(rect(b[0] - 1, bottom, lower[1] + 1, lo1 + 1))
            return subtract(S, cuts) if cuts else S

        S = self.read.contours("S")
        bars = hryvnia(bbox(S), S)
        self.add(0x20B4, no_slivers(hryvnia_opening(S, bars) + bars))

        def ticks(b, *at):
            """Short strokes above and below the letter, as on $ ¢ ₿."""
            return [
                bar(b[0] + width(b) * x, y, b[0] + width(b) * x + stem * 0.8, y + 110, cut)
                for x in at
                for y in (-90, cap - 20)
            ]

        currency(0x20BF, "B", lambda b: ticks(b, 0.25, 0.55))  # ₿ bitcoin: B with two
        currency(0x20A1, "C", lambda b: ticks(b, 0.25, 0.55))  # ₡ colón: C with two
        currency(  # ₣ franc: F with a bar across the stem
            0x20A3,
            "F",
            lambda b: [
                bar(b[0] - width(b) * 0.2, cap * 0.2, b[0] + width(b) * 0.55, cap * 0.2 + thin, cut)
            ],
        )
        currency(  # ₤ lira: £ with a second bar
            0x20A4,
            "£",
            lambda b: [
                bar(
                    b[0] + width(b) * 0.05,
                    cap * 0.28,
                    b[0] + width(b) * 0.7,
                    cap * 0.28 + thin,
                    cut,
                )
            ],
        )
        barred(0x20A6, "N", lambda b, _: two_bars(b, cap * 0.47))  # ₦ naira
        currency(  # ₫ dong: đ underlined
            0x20AB,
            "đ",
            lambda b: [bar(b[0], self.desc * 0.55 - thin, b[2], self.desc * 0.55, cut)],
        )
        # ₭ kip: K with a bar across. Where the bar crosses the junction of the
        # arms, the Regular left a sliver of a hole under it: filled.
        K = self.read.contours("K")
        b = bbox(K)
        kip = union(
            K + [bar(b[0] - 30, cap * 0.5 - thin / 2, b[2] + 10, cap * 0.5 + thin / 2, cut)]
        )
        self.add(0x20AD, [c for c in kip if area(c) < 0 or area(c) >= stem**2])
        currency(  # ₮ tugrik: T with two slanted strokes across the stem
            0x20AE,
            "T",
            lambda b: [
                rising(
                    b[0] + width(b) * 0.2, cap * y, b[0] + width(b) * 0.8, cap * y + 100, thin * 0.9
                )
                for y in (0.18, 0.18 + max(0.24, thin * 2.2 / cap))
            ],
        )
        currency(0x20B2, "G", lambda b: ticks(b, 0.4))  # ₲ guarani: G with one
        currency(0x20B5, "C", lambda b: ticks(b, 0.4))  # ₵ cedi: C with one
        currency(  # ₸ tenge: T with a second bar under the first
            0x20B8,
            "T",
            lambda b: [
                bar(
                    b[0], cap - self.bar * 2.9, b[2], cap - self.bar * 1.9, cut
                )  # under the top bar
            ],
        )
        # ₨ rupee sign: R and s
        r_, s_ = self.read.contours("R"), self.read.contours("s")
        self.add(0x20A8, r_ + move(s_, bbox(r_)[2] + 30 - bbox(s_)[0], 0))
        # ₪ shekel: two interlocking hooks
        st = stem * 0.9
        sw, sh = max(470, st * 5.2), cap * 0.8
        self.add(
            0x20AA,
            [
                stroke([(0, 0), (0, sh), (sw * 0.62, sh), (sw * 0.62, sh * 0.35)], st, st),
                stroke([(sw * 0.38, sh * 0.65), (sw * 0.38, 0), (sw, 0), (sw, sh)], st, st),
            ],
        )
        # ₼ manat: an arch and a stroke rising through it
        mw, mh = 440, cap * 0.72
        self.add(
            0x20BC,
            [
                stroke([(0, 0), (0, mh), (mw, mh), (mw, 0)], stem * 0.9, stem * 0.9),
                bar(mw / 2 - thin / 2, mh * 0.2, mw / 2 + thin / 2, cap, cut),
            ],
        )
        currency(  # ₺ lira: L with two rising strokes
            0x20BA,
            "L",
            lambda b: [
                stroke([(b[0] - 40, cap * y), (b[0] + width(b) * 0.75, cap * y + 130)], thin)
                for y in (0.32, 0.52)
            ],
        )


def add_latin(font: TTFont):
    """Add the missing Latin characters, punctuation and symbols."""
    latin = _Latin(font)
    latin.onto_cap_height()
    latin.superiors_inferiors_fractions()
    latin.symbols()
    latin.letters()
    latin.punctuation()
    latin.arrows()
    latin.math()
    latin.currencies()
    latin.new.write(font)
