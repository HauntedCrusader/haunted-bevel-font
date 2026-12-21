"""Builders for the capitals of the basic Cyrillic alphabet (U+0400–045F,
and Ґ).

Every builder draws one capital from x = 0 and returns its shape, and is
named after the letter's Unicode name (Щ is CYRILLIC CAPITAL LETTER SHCHA:
shcha). Builders take (depth, upturn): the depth of descenders and the height
of upturns. For the capital they are left out (the capital's values); for the
lowercase, alphabet.py passes the lowercase values divided by the
small-capital scale, so the same builder also draws the lowercase letter,
which small_cap() then scales down. Most letters have neither and ignore them.
"""

import math

from ..geometry import (
    Shape,
    bbox,
    crossings_h,
    embolden_xy,
    intersect,
    make_clockwise,
    mirror_h,
    move,
    polyline,
    rect,
    scale_xy,
    subtract,
)


class BasicCapitals:
    """Mixed into Letters (alphabet.py), next to Parts."""

    def block(self, x0, y0, x1, y1) -> list:
        """A rectangle with the small cut on all four corners (a stem, a bar)."""
        cut = self.cut
        return rect(x0, y0, x1, y1, cut, cut, cut, cut)

    def _depth(self, depth):
        return self.tail_depth if depth is None else depth

    # ---- the basic alphabet ----

    def ghe(self, depth=None, upturn=None) -> Shape:  # Г
        v, cap, t, cut = self.stem, self.cap, self.bar, self.cut
        return [
            rect(0, 0, v, cap, bl=cut, br=cut, tl=cut),
            rect(0, cap - t, self.width_E, cap, tl=cut, tr=cut, br=cut),
        ]

    def ghe_upturn(self, depth=None, upturn=None) -> Shape:  # Ґ
        upturn = self.upturn if upturn is None else upturn
        v, cap, t, cut, wE = self.stem, self.cap, self.bar, self.cut, self.width_E
        return [*self.ghe(), rect(wE - v, cap - t, wE, cap + upturn, tl=cut, tr=cut)]

    def pe(self, depth=None, upturn=None) -> Shape:  # П
        v, cap, t, cut, W = self.stem, self.cap, self.bar, self.cut, self.width
        return [
            rect(0, 0, v, cap, bl=cut, br=cut, tl=cut),
            rect(W - v, 0, W, cap, bl=cut, br=cut, tr=cut),
            rect(0, cap - t, W, cap, tl=cut, tr=cut),
        ]

    def tse(self, depth=None, upturn=None) -> Shape:  # Ц
        depth = self._depth(depth)
        v, t, cut, W = self.stem, self.bar, self.cut, self.width
        return [
            *self.cup(W, self.cap, [0, W - v]),
            rect(W, -depth, W + v, t, bl=cut, br=cut),
            rect(0, 0, W + v, t, bl=cut, br=cut),
        ]

    def sha(self, depth=None, upturn=None) -> Shape:  # Ш
        v, w = self.stem, self.width_sha
        return self.cup(w, self.cap, [0, w / 2 - v / 2, w - v])

    def shcha(self, depth=None, upturn=None) -> Shape:  # Щ
        depth = self._depth(depth)
        v, t, cut, w = self.stem, self.bar, self.cut, self.width_sha
        return [
            *self.sha(),
            rect(0, 0, w + v, t, bl=cut, br=cut),
            rect(w, -depth, w + v, t, bl=cut, br=cut),
        ]

    def dzhe(self, depth=None, upturn=None) -> Shape:  # Џ
        depth = self._depth(depth)
        v, t, cut, W = self.stem, self.bar, self.cut, self.width
        return [
            *self.cup(W, self.cap, [0, W - v]),
            rect(W / 2 - v / 2, -depth, W / 2 + v / 2, t, bl=cut, br=cut),
        ]

    def de(self, depth=None, upturn=None) -> Shape:  # Д: a house on two feet
        depth = self._depth(depth)
        v, cap, t, cut = self.stem, self.cap, self.bar, self.cut
        a, w = self.de_inset, self.width_de
        return [
            rect(0, -depth, v, t, bl=cut, br=cut),
            rect(w - v, -depth, w, t, bl=cut, br=cut),
            rect(0, 0, w, t),
            rect(a, 0, a + v, cap, tl=cut),
            rect(w - a - v, 0, w - a, cap, tr=cut),
            rect(a, cap - t, w - a, cap, tl=cut, tr=cut),
        ]

    def el(self, depth=None, upturn=None, *, height=None, width=None, inset=None) -> Shape:
        """Л: the left leg kicks out at 45° at the foot. `height`, `width` and
        `inset` (room for the leg) default to the capital's."""
        h = self.cap if height is None else height
        a = self.el_inset if inset is None else inset
        w = a + self.width if width is None else width
        v, t, cut = self.stem, self.bar, self.cut
        xc = a + v / 2
        ky = a - 0.2071 * v
        leg = polyline([(xc, h + v), (xc, ky), (xc - ky - v * 2, -v * 2)], v)
        leg = intersect(leg, [rect(-v * 4, 0, w, h)])
        return [
            *leg,
            rect(a, h - t, w, h, tl=cut, tr=cut),
            rect(w - v, 0, w, h, bl=cut, br=cut, tr=cut),
        ]

    def soft_sign(self, depth=None, upturn=None) -> Shape:  # Ь
        return [list(c) for c in self.soft]

    def hard_sign(self, depth=None, upturn=None) -> Shape:  # Ъ
        flag = self.width * 0.32
        v, cap, t, cut = self.stem, self.cap, self.bar, self.cut
        return [*move(self.soft, flag, 0), rect(0, cap - t, flag + v, cap, bl=cut, tl=cut)]

    def yeru(self, depth=None, upturn=None) -> Shape:  # Ы
        gap = self.sb_stem * 2 * 0.62 + self.stem * 0.3  # two stem sidebearings, a bit tighter
        x = self.width_soft + gap
        return [*self.soft_sign(), self.block(x, 0, x + self.stem, self.cap)]

    def be(self, depth=None, upturn=None) -> Shape:  # Б
        cap, t, cut = self.cap, self.bar, self.cut
        return [*self.soft_sign(), rect(0, cap - t, self.width_E, cap, tl=cut, tr=cut, br=cut)]

    def lje(self, depth=None, upturn=None) -> Shape:  # Љ
        w = self.el_inset + self.width * 0.86
        return self.el(width=w) + move(self.soft, w - self.stem, 0)

    def nje(self, depth=None, upturn=None) -> Shape:  # Њ
        v, cap, t, cut = self.stem, self.cap, self.bar, self.cut
        x1 = self.width * 0.78 - v
        top = self.bowl_top
        return [
            self.block(0, 0, v, cap),
            rect(x1, 0, x1 + v, cap, tl=cut, tr=cut),
            *move(self.soft, x1, 0),
            rect(v / 2, top - t, x1 + v, top),
        ]

    def i(self, depth=None, upturn=None) -> Shape:
        """И: N turned around, with the diagonal's weight measured on N."""
        v, cap, W = self.stem, self.cap, self.width
        dx = W - 2 * v
        lo, hi = 1.0, cap * 0.9  # vertical thickness giving the same diagonal weight
        for _ in range(60):
            m = (lo + hi) / 2
            if m * dx / math.hypot(dx, cap - m) < self.diagonal:
                lo = m
            else:
                hi = m
        dv = lo

        def at(x, y0, y1):  # point on the line from (v, y0) to (W - v, y1)
            return (x, y0 + (y1 - y0) * (x - v) / dx)

        x0, x1 = v * 0.35, W - v * 0.35
        diagonal = make_clockwise(
            [at(x0, 0, cap - dv), at(x0, dv, cap), at(x1, dv, cap), at(x1, 0, cap - dv)]
        )
        diagonal = intersect([diagonal], [rect(0, 0, W, cap)])
        return [*diagonal, self.block(0, 0, v, cap), self.block(W - v, 0, W, cap)]

    def zhe(self, depth=None, upturn=None) -> Shape:
        """Ж: a centre stem with the arms of K and their mirror image."""
        v, cap = self.stem, self.cap
        K = self.contours("K")
        bK = bbox(K)
        xs = bK[0] + v
        arms = subtract(K, [rect(bK[0] - 5, -5, xs, cap + 5)])
        wh = crossings_h(arms, cap * 0.9)
        wh = wh[1] - wh[0]
        s = 0.8  # the arms are narrowed a little, weight kept
        a = wh * (1 - s) / 2
        arms = embolden_xy(scale_xy(arms, s, 1, xs, 0), a, 0)
        arms = move(arms, -xs, 0)  # cut edge now at x = -a
        cx = bbox(arms)[2] + v / 2
        right = move(arms, cx + v / 2 - 1, 0)
        left = mirror_h(right, cx)
        return [self.block(cx - v / 2, 0, cx + v / 2, cap), *right, *left]

    def che(self, depth=None, upturn=None) -> Shape:  # Ч
        v, cap, t, cut, r, W = self.stem, self.cap, self.bar, self.cut, self.inner_cut, self.width
        turn = self.turn_cut
        y0 = cap * 0.34
        stem_and_bar = make_clockwise(
            [
                (0, cap - cut),
                (cut, cap),
                (v - cut, cap),
                (v, cap - cut),
                (v, y0 + t + r),
                (v + r, y0 + t),
                (W - v / 2, y0 + t),
                (W - v / 2, y0),
                (turn, y0),
                (0, y0 + turn),
            ]
        )
        return [stem_and_bar, self.block(W - v, 0, W, cap)]

    def yu(self, depth=None, upturn=None) -> Shape:  # Ю
        v, cap = self.stem, self.cap
        x = v + self.width * 0.2
        w = self.width_O * 0.86
        bar_bottom, bar_top = self.crossbar
        return [
            self.block(0, 0, v, cap),
            rect(v / 2, bar_bottom, x + v / 2, bar_top),
            *self.frame(x, 0, x + w, cap),
        ]

    def ef(self, depth=None, upturn=None) -> Shape:  # Ф
        v, cap = self.stem, self.cap
        w = self.width * 1.38
        return [
            *self.frame(0, cap * 0.1, w, cap * 0.9),
            self.block(w / 2 - v / 2, 0, w / 2 + v / 2, cap),
        ]

    def ya(self, depth=None, upturn=None) -> Shape:  # Я: R turned around
        R = self.contours("R")
        b = bbox(R)
        return mirror_h(R, (b[0] + b[2]) / 2)

    def e_reversed(self, depth=None, upturn=None) -> Shape:  # Э
        C = self.contours("C")
        b = bbox(C)
        bar_bottom, bar_top = self.crossbar
        x0 = b[0] + self.width_C * 0.32
        return [
            *mirror_h(C, (b[0] + b[2]) / 2),
            rect(x0, bar_bottom, b[2] - self.stem / 2, bar_top, tl=self.cut, bl=self.cut),
        ]

    def ukrainian_ie(self, depth=None, upturn=None) -> Shape:  # Є
        C = self.contours("C")
        b = bbox(C)
        bar_bottom, bar_top = self.crossbar
        x1 = b[0] + self.width_C * 0.68
        return [*C, rect(b[0] + self.stem / 2, bar_bottom, x1, bar_top, tr=self.cut, br=self.cut)]

    def ze(self, depth=None, upturn=None) -> Shape:  # З: the digit 3
        return self.contours("3")

    def u(self, depth=None, upturn=None) -> Shape:  # У: the lowercase y, standing on the baseline
        y = self.contours("y")
        b = bbox(y)
        return scale_xy(move(y, 0, -b[1]), 1, self.cap / (b[3] - b[1]))

    def tshe(self, depth=None, upturn=None) -> Shape:  # Ћ
        v, cap, t, cut, W = self.stem, self.cap, self.bar, self.cut, self.width
        a = W * 0.26
        return [
            self.block(0, cap - t, W * 0.92, cap),
            rect(a, 0, a + v, cap, bl=cut, br=cut),
            *self.arch(a, a + W, cap * 0.6),
        ]

    def dje(self, depth=None, upturn=None) -> Shape:  # Ђ: Ћ whose leg hooks below
        a = self.width * 0.26
        return self.tshe() + self.hook(a + self.width, self._depth(depth))
