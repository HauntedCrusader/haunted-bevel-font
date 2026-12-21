"""The complete modern (monotonic) Greek alphabet in the font's design:
capitals, lowercase, final sigma, tonos, dialytika and Greek punctuation.

Letters that Greek shares with Latin point to the Latin glyphs; the others
are built from Latin parts (o, c, n, u, v…) and from bars as thick as the
bars of E. The glyphs are added in a fixed order: it is the order they get
in the font.
"""

import math

from fontTools.ttLib import TTFont

from .geometry import (
    Shape,
    bar,
    bbox,
    crossings_h,
    crossings_v,
    cut_stroke,
    embolden_xy,
    intersect,
    move,
    polyline,
    rect,
    rotate,
    snap45,
    square_ring,
)
from .glyphs import GlyphReader, NewGlyphs, extra_contours

SIDEBEARING = 40
SAME_AS_LATIN = dict(zip("ΑΒΕΖΗΙΚΜΝΟΡΤΥΧ", "ABEZHIKMNOPTYX", strict=True))


class _Greek:
    def __init__(self, font: TTFont):
        self.read = GlyphReader(font)
        self.new = NewGlyphs()
        self.made: dict[str, tuple[Shape, int]] = {}  # letter -> (shape, advance), for accents
        C = self.read.contours
        self.stem = self.read.stem
        self.cap = self.read.cap_height
        self.xh = self.read.x_height
        self.asc = self.read.ascender
        self.desc = self.read.descender
        self.cut = max(4, round(self.stem * 0.12))  # small corner cut
        self.outer_cut = round(self.stem * 0.45)  # cut on the outer corners of bowls
        E = C("E")
        bE = bbox(E)
        ys = crossings_v(E, (bE[0] + self.stem + bE[2]) / 2)
        self.bar = ys[1] - ys[0]  # thickness of E's bars
        self.e_width = bE[2] - bE[0]

    # ---- helpers ----

    def cut_bar(self, x0, y0, x1, y1, cut=None):
        """A bar with the small corner cut (or `cut`). Called R(...) below."""
        return bar(x0, y0, x1, y1, self.cut if cut is None else cut)

    def add(self, letter: str, shape: Shape, advance: int | None = None):
        b = bbox(shape)
        shape = move(shape, SIDEBEARING - b[0], 0)
        width = advance or round(b[2] - b[0] + 2 * SIDEBEARING)
        self.new.add(f"uni{ord(letter):04X}", shape, width, ord(letter))
        self.made[letter] = (shape, width)

    def add_accented(self, letter: str, shape: Shape, advance: int):
        """Add a letter with an accent over it, where its base letter stands
        (not moved to the sidebearing: an accent wider than ι must not push
        the ι to the right)."""
        self.new.add(f"uni{ord(letter):04X}", shape, advance, ord(letter))
        self.made[letter] = (shape, advance)

    def same_as_latin(self, letter: str, latin: str):
        self.new.map(ord(letter), self.read.name(latin))
        self.made[letter] = (self.read.contours(latin), self.read.advance(latin))

    def same_as_glyph(self, letter: str, codepoint: int):
        """The letter uses the glyph of another character (Ω = Ohm sign…)."""
        self.new.map(ord(letter), self.read.cmap[codepoint])
        self.made[letter] = (self.read.contours_of(codepoint), self.read.advance_of(codepoint))

    def made_copy(self, letter: str) -> tuple[Shape, int]:
        shape, width = self.made[letter]
        return [list(c) for c in shape], width

    # ---- capitals ----

    def capitals(self):
        C, h, cap, t, cut = self.read.contours, self.stem, self.cap, self.bar, self.cut
        R, lw = self.cut_bar, self.e_width
        for letter, latin in SAME_AS_LATIN.items():
            self.same_as_latin(letter, latin)
        self.add("Γ", [R(0, 0, h, cap), R(0, cap - t, lw * 0.95, cap)])
        self.same_as_glyph("Δ", 0x2206)  # increment
        o_cap = C("O")
        bo = bbox(o_cap)
        mid = (bo[1] + bo[3]) / 2
        inset = (
            h + (bo[2] - bo[0] - 2 * h) * 0.2
        )  # the bar stays clear of the sides in every weight
        self.add("Θ", [*o_cap, R(bo[0] + inset, mid - t / 2, bo[2] - inset, mid + t / 2)])
        V = C("V")
        bv = bbox(V)
        self.add("Λ", rotate(V, 180, (bv[0] + bv[2]) / 2, (bv[1] + bv[3]) / 2))
        self.add(
            "Ξ",
            [
                R(0, cap - t, lw * 1.05, cap),
                R(lw * 0.15, cap / 2 - t / 2, lw * 0.9, cap / 2 + t / 2),
                R(0, 0, lw * 1.05, t),
            ],
        )
        self.same_as_glyph("Π", 0x3A0)
        self.same_as_glyph("Σ", 0x3A3)
        fw = cap * 0.95
        self.add(
            "Φ",
            [
                *square_ring(0, cap * 0.14, fw, cap * 0.86, h, self.outer_cut * 1.6),
                R(fw / 2 - h / 2, 0, fw / 2 + h / 2, cap, cut),
            ],
        )
        self.add("Ψ", self._psi_capital())
        self.same_as_glyph("Ω", 0x2126)  # Ohm sign

    def _psi_capital(self) -> Shape:
        """Ψ: two arms joined by a cup, and the centre stem."""
        h, cap, cut, R = self.stem, self.cap, self.cut, self.cut_bar
        pw = cap * 0.9
        base = cap * 0.32  # where the arms turn into the cup
        k = self.outer_cut * 1.5
        cup = [
            (0, base + k),
            (k, base),
            (pw - k, base),
            (pw, base + k),
            (pw, base + k + h),
            (pw - h, base + k + h * 0.6),
            (pw - h, base + h),
            (h, base + h),
            (h, base + k + h * 0.6),
            (0, base + k + h),
        ][::-1]
        return [
            R(0, base, h, cap, cut),
            R(pw - h, base, pw, cap, cut),
            cup,
            R(pw / 2 - h / 2, 0, pw / 2 + h / 2, cap, cut),
        ]

    # ---- lowercase ----

    def lowercase(self):
        self._lowercase_alpha_to_kappa()
        self._lowercase_lambda_to_omega()

    def _lowercase_alpha_to_kappa(self):
        C, h, cap, xh, asc, desc = (
            self.read.contours,
            self.stem,
            self.cap,
            self.xh,
            self.asc,
            self.desc,
        )
        t, cut, ci, R = self.bar, self.cut, self.outer_cut, self.cut_bar
        a = C("a")
        ba = bbox(a)
        self.add("α", [*a, R(ba[2] - h, 0, ba[2] + h * 1.1, h, cut)])
        self.add("β", self._beta())
        v = C("v")
        bv = bbox(v)
        cx = (bv[0] + bv[2]) / 2
        self.add("γ", [*v, R(cx - h / 2, desc, cx + h / 2, h, cut)])
        o = C("o")
        bo = bbox(o)
        ow = bo[2] - bo[0]
        self.add(
            "δ",
            [
                *o,
                rect(bo[0], xh - h * 2, bo[0] + h, asc, tl=ci),
                rect(bo[0], asc - t, bo[2] - h * 0.2, asc, tl=ci, tr=cut, br=cut),
            ],
        )
        c = C("c")
        bc = bbox(c)
        self.add(
            "ε", [*c, R(bc[0], xh / 2 - h / 2, bc[0] + (bc[2] - bc[0]) * 0.78, xh / 2 + h / 2)]
        )
        zeta_width = ow * 0.95
        self.add("ζ", self._zeta(zeta_width))
        n = C("n")
        bn = bbox(n)
        self.add("η", [*n, R(bn[2] - h, desc, bn[2], h * 2, cut)])
        zero = [[(x, y * asc / cap) for x, y in c_] for c_ in C("0")]
        # the bar joins both sides of the counter (one stem in from the edges
        # fell short of the right side by 2 to 3 units in the Medium and Bold)
        inner = crossings_h(zero, asc / 2)[1:3]
        self.add("θ", [*zero, R(inner[0] - 1, asc / 2 - h / 2, inner[1] + 1, asc / 2 + h / 2)])
        dotless_i = self.read.contours_of(0x131)
        bi = bbox(dotless_i)
        self.add("ι", [*dotless_i, R(bi[0], 0, bi[2] + h * 1.3, h, cut)])
        self.same_as_glyph("κ", 0x138)  # kra

    def _lowercase_lambda_to_omega(self):
        C, h, xh, asc, desc = self.read.contours, self.stem, self.xh, self.asc, self.desc
        t, cut, ci, R = self.bar, self.cut, self.outer_cut, self.cut_bar
        o = C("o")
        bo = bbox(o)
        ow = bo[2] - bo[0]
        c = C("c")
        bc = bbox(c)
        zeta_width = ow * 0.95
        self.add("λ", self._lambda(ow))
        self.same_as_glyph("μ", 0xB5)  # micro sign
        self.same_as_latin("ν", "v")
        mid = (asc + t) / 2
        self.add(
            "ξ", self._zeta(zeta_width, [R(h * 0.6, mid - t / 2, zeta_width * 0.85, mid + t / 2)])
        )
        self.same_as_latin("ο", "o")
        pw = ow * 1.12
        self.add(
            "π",
            [
                R(0, xh - t, pw, xh),
                R(pw * 0.18, 0, pw * 0.18 + h, xh, cut),
                R(pw * 0.78 - h, 0, pw * 0.78, xh, cut),
            ],
        )
        self.add("ρ", [*o, R(bo[0], desc, bo[0] + h, h * 2, cut)])
        self.add("ς", [*c, R(bc[2] - h * 1.1, desc, bc[2], h, cut)])
        o_top = crossings_v(o, (bo[0] + bo[2]) / 2)
        o_top = o_top[-1] - o_top[-2]  # thickness of the top of o
        self.add(
            "σ", [*o, rect((bo[0] + bo[2]) / 2, xh - o_top, bo[2] + ow * 0.32, xh, tr=cut, br=cut)]
        )
        tw = ow * 0.95
        self.add(
            "τ",
            [
                R(0, xh - t, tw, xh, cut),
                R(tw / 2 - h / 2, 0, tw / 2 + h / 2, xh, cut),
                R(tw / 2 - h / 2, 0, tw / 2 + h * 1.4, t, cut),
            ],
        )
        u = C("u")
        self.add("υ", u)
        fw = ow * 1.15
        self.add(
            "φ",
            [
                *square_ring(0, 0, fw, xh, h, ci * 1.4),
                R(fw / 2 - h / 2, desc, fw / 2 + h / 2, self.cap, cut),
            ],
        )
        x = C("x")
        bx = bbox(x)
        # χ: x stretched from the descender to the x-height
        self.add(
            "χ",
            [
                [(px, desc + (py - bx[1]) * (xh - desc) / (bx[3] - bx[1])) for px, py in c_]
                for c_ in x
            ],
        )
        self.add("ψ", self._psi(u))
        self.add("ω", [self._omega(ow * 1.45)])

    def _beta(self) -> Shape:
        """β: B stretched to the ascender, weight restored, and a stem down."""
        h, cap, asc, desc = self.stem, self.cap, self.asc, self.desc
        B = self.read.contours("B")
        bB = bbox(B)
        B = [[(bB[0] + (x - bB[0]) * 0.88, y * asc / cap) for x, y in c] for c in B]
        b = bbox(B)
        ys = crossings_v(B, (b[0] + b[2]) / 2)
        bar_after = ys[1] - ys[0]  # bar thickness after stretching
        B = embolden_xy(B, h * 0.06, -(bar_after - bar_after * cap / asc) / 2)
        B = snap45(B, math.degrees(math.atan2(asc / cap, 0.88)))  # corner cuts back to 45°
        bx = bbox(B)[0]
        return [*B, self.cut_bar(bx, desc, bx + h, h * 2, self.cut)]

    def _zeta(self, width, extra=()) -> Shape:
        """ζ (and ξ, with an extra bar): top bar, a diagonal, a bottom bar
        with a hook down."""
        h, asc, desc, t, R = self.stem, self.asc, self.desc, self.bar, self.cut_bar
        shape = [R(h * 0.1, asc - t, width, asc)]
        top = (width - h * 0.55, asc - t / 2)
        bend = (h * 0.55, h * 1.2)
        dx, dy = top[0] - bend[0], top[1] - bend[1]
        length = math.hypot(dx, dy)
        top = (
            top[0] + dx / length * h * 2,
            top[1] + dy / length * h * 2,
        )  # runs on into the top bar
        shape += intersect(
            polyline([top, bend, (h * 0.55, -h)], h), [rect(0, 0, width, asc - t / 2)]
        )
        shape += [R(0, 0, width, t), R(width - h, desc, width, t)]
        return shape + list(extra)

    def _lambda(self, o_width) -> Shape:
        """λ: a long diagonal, a short one, and a flag at the top."""
        h, asc = self.stem, self.asc
        width = o_width * 1.0 + h * 0.6
        long_leg = cut_stroke(
            (h * 1.2, asc - h / 2), (width - h * 0.55, 0), h * 1.08, (0, 0, width, asc)
        )
        xm = h * 1.2 + (width - h * 1.75) * 0.5
        ym = asc - h / 2 - (asc - h / 2) * 0.5
        short_leg = cut_stroke((xm, ym), (h * 0.55, 0), h * 1.08, (0, 0, width, ym))
        flag_end = max(crossings_h(long_leg, asc - h + 0.5))  # flush with the stroke's right edge
        return long_leg + short_leg + [self.cut_bar(0, asc - h, flag_end, asc, self.cut)]

    def _psi(self, u: Shape) -> Shape:
        """ψ: u widened in the middle so the stem has room on both sides, the
        stem from the descender to the cap height (as in φ)."""
        h, desc = self.stem, self.desc
        bu = bbox(u)
        counter_width = bu[2] - bu[0] - 2 * h
        gap = max(counter_width * 0.55, h * 0.75)
        widen = max(0, 2 * gap + h - counter_width)
        mx = (bu[0] + bu[2]) / 2
        wide = [[(x + widen if x > mx else x, y) for x, y in c] for c in u]
        cx = mx + widen / 2
        return [*wide, self.cut_bar(cx - h / 2, desc, cx + h / 2, self.cap, self.cut)]

    def _omega(self, ww):
        """ω: a wide cup with a short stem in the middle, as one contour."""
        h, xh, ci = self.stem, self.xh, self.outer_cut
        return [
            (0, xh),
            (h, xh),
            (h, ci + h * 0.6),
            (ci + h * 0.6, h),
            (ww / 2 - h / 2, h),
            (ww / 2 - h / 2, xh * 0.62),
            (ww / 2 + h / 2, xh * 0.62),
            (ww / 2 + h / 2, h),
            (ww - ci - h * 0.6, h),
            (ww - h, ci + h * 0.6),
            (ww - h, xh),
            (ww, xh),
            (ww, ci),
            (ww - ci, 0),
            (ci, 0),
            (0, ci),
        ][::-1]

    # ---- accents ----

    def accented(self):
        C, h, cap = self.read.contours, self.stem, self.cap
        acute = extra_contours(C("á"), C("a"))  # the acute is already a 45° bar (marks.py)
        tonos = move(acute, -bbox(acute)[0], -bbox(acute)[1])
        tb = bbox(tonos)
        tonos_width, tonos_height = tb[2], tb[3]
        # the dieresis keeps the height it has on Latin ä and Ä (heavier
        # weights have bigger dots, so it is not the height of the acute)
        dieresis = extra_contours(C("ä"), C("a"))
        b = bbox(dieresis)
        dieresis, dieresis_y = move(dieresis, -b[0], -b[1]), b[1]
        dieresis_cap = extra_contours(C("Ä"), C("A"))
        b = bbox(dieresis_cap)
        dieresis_cap, dieresis_y_cap = move(dieresis_cap, -b[0], -b[1]), b[1]
        dieresis_cap_width = bbox(dieresis_cap)[2]
        accent_y = bbox(acute)[1]  # accent height on the lowercase
        accent_y_cap = bbox(extra_contours(C("Á"), C("A")))[1]

        self.add("΄", move(tonos, 0, accent_y_cap))  # tonos, spacing
        # dialytika tonos: the dots move apart and the tonos sits between
        # them, centred on the dots' height
        dots = sorted(dieresis, key=lambda c: bbox([c])[0])
        left, right = dots[0], dots[-1]
        dot_width = bbox([left])[2] - bbox([left])[0]
        dot_height = bbox([left])[3] - bbox([left])[1]
        gap = tonos_width + h * 0.7
        right_dx = dot_width + gap - (bbox([right])[0] - bbox([left])[0])
        dialytika_tonos = (
            move([left], 0, dieresis_y)
            + move([right], right_dx, dieresis_y)
            + move(tonos, dot_width + h * 0.35, dieresis_y + (dot_height - tonos_height) / 2)
        )
        self.add("΅", dialytika_tonos)

        def put_over(letter, accent, y):
            shape, width = self.made_copy(letter)
            b, ab = bbox(shape), bbox(accent)
            return shape + move(accent, (b[0] + b[2]) / 2 - (ab[0] + ab[2]) / 2, y), width

        for accented, base in zip("άέήίόύώ", "αεηιουω", strict=True):
            self.add_accented(accented, *put_over(base, tonos, accent_y))
        for accented, base in zip("ϊϋ", "ιυ", strict=True):
            self.add_accented(accented, *put_over(base, dieresis, dieresis_y))
        for accented, base in zip("ΐΰ", "ιυ", strict=True):
            self.add_accented(accented, *put_over(base, dialytika_tonos, 0))
        # capitals with tonos: the accent goes to the upper left
        for accented, base in zip("ΆΈΉΊΌΎΏ", "ΑΕΗΙΟΥΩ", strict=True):
            shape, _ = self.made_copy(base)
            b = bbox(shape)
            self.add(
                accented,
                shape + move(tonos, b[0] - tonos_width - h * 0.15, cap - tonos_height * 0.75),
            )
        for accented, base in zip("ΪΫ", "ΙΥ", strict=True):
            shape, width = self.made_copy(base)
            b = bbox(shape)
            dx = (b[0] + b[2]) / 2 - dieresis_cap_width / 2
            self.add_accented(accented, shape + move(dieresis_cap, dx, dieresis_y_cap), width)

    def punctuation(self):
        self.new.map(0x37E, self.read.name(";"))  # Greek question mark
        self.new.map(0x387, self.read.name("·"))  # ano teleia


def add_greek(font: TTFont):
    """Add the Greek alphabet."""
    greek = _Greek(font)
    greek.capitals()
    greek.lowercase()
    greek.accented()
    greek.punctuation()
    greek.new.write(font)
