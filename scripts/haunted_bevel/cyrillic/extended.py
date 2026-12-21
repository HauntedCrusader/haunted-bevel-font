"""Builders for the capitals of Cyrillic Extended (U+0460–04FF).

Each builder is named after the letter's Unicode name (Ң is CYRILLIC
CAPITAL LETTER EN WITH DESCENDER: en_with_descender) and takes
(depth, upturn) like the basic capitals (see capitals.py). Letters that are
a basic letter plus an accent (Ӂ, Ӥ…) need no builder of their own: their
line in letters.toml names the basic builder and the accent.
"""

import math
from functools import cached_property

from ..geometry import (
    Shape,
    bbox,
    crossings_h,
    crossings_v,
    cut_stroke,
    embolden_xy,
    intersect,
    make_clockwise,
    move,
    rect,
    rotate,
    scale_xy,
    subtract,
    union,
)
from .metrics import at_zero

# Latin capitals reused by the extended letters, moved to x = 0
LATIN_PARTS = "KXHMCTYAVO"
KA_SHIFT = 0.8  # Ҝ: how far its arms move out from the stem, × stem
KA_STROKE = 0.55  # Ҝ: width of its vertical stroke, × stem
KA_TICK = 0.6  # Ҝ heavy: where the stroke leaves the arm's upper edge, × cap height


def _ink_between(shape, x, y0, y1) -> bool:
    """Whether the vertical line at x touches ink between y0 and y1."""
    ys = crossings_v(shape, x)
    return any(a < y1 and b > y0 for a, b in zip(ys[::2], ys[1::2], strict=False))


def _line_meet(a, b):
    """Where the line through the two points of a meets the line through b."""
    (x1, y1), (x2, y2) = a
    (x3, y3), (x4, y4) = b
    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
    return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))


class ExtendedCapitals:
    """Mixed into Letters (alphabet.py), next to Parts and BasicCapitals."""

    @cached_property
    def latin(self) -> dict[str, Shape]:
        return {ch: at_zero(self.contours(ch)) for ch in LATIN_PARTS}

    @cached_property
    def latin_width(self) -> dict[str, float]:
        return {ch: bbox(shape)[2] for ch, shape in self.latin.items()}

    # ---- shapes shared by several letters ----

    def e_cap(self) -> Shape:
        """A capital "e": C closed by a bar (Ҽ, Ә)."""
        v, cap, t, ym, wC = self.stem, self.cap, self.bar, self.crossbar_mid, self.width_C
        return [
            *self.latin["C"],
            rect(v / 2, ym - t / 2, wC - v / 2, ym + t / 2),
            rect(wC - v, ym - t / 2, wC, cap * 0.72),
        ]

    def omega_shape(self, middle=0.62) -> Shape:
        """Ѡ: three stems on a rounded base, the middle one `middle` high."""
        v, cap, t, cut = self.stem, self.cap, self.bar, self.cut
        R, r = self.outer_cut, self.inner_cut
        w = self.width_sha
        cx = w / 2
        base = [rect(0, 0, w, cap, bl=R, br=R, tl=cut, tr=cut)]
        return subtract(
            base,
            [
                rect(v, t, cx - v / 2, cap + 5, bl=r),
                rect(cx + v / 2, t, w - v, cap + 5, br=r),
                rect(cx - v / 2 - 1, cap * middle, cx + v / 2 + 1, cap + 5),
            ],
        )

    @cached_property
    def a_wide(self) -> Shape:
        """A, widened if needed so a stem fits in its counter with a clear
        gap on each side (Ѧ)."""
        v, W = self.stem, self.width
        A = self.latin["A"]
        xs = crossings_h(A, 1)
        leg = xs[1] - xs[0]
        inner = xs[2] - xs[1]
        needed = v + 2 * max(v * 0.75, W * 0.12)  # stem plus a clear gap each side
        s = max(1.0, (needed - leg) / max(inner - leg, 1) if inner < needed else 1.0)
        if s > 1:
            return at_zero(embolden_xy(scale_xy(A, s, 1), leg * (s - 1) / 2, 0))
        return A

    @property
    def big_yus_bar(self) -> float:
        """Height of Ѫ's bar (also where the iotified Ѭ joins it)."""
        return self.cap * 0.44

    def soft_crossed(self, long_bar: bool) -> Shape:
        """Ѣ (long bar) and Ҍ (short bar): Ь with a bar across the stem."""
        v, t, W = self.stem, self.bar, self.width
        flag = W * (0.3 if long_bar else 0.2)
        y = self.cap * 0.8
        reach = W * 0.32 if long_bar else flag
        return move(self.soft, flag, 0) + [self.block(0, y - t / 2, flag + v + reach, y + t / 2)]

    # ---- the letters ----

    def omega(self, depth=None, upturn=None) -> Shape:  # Ѡ (with titlo: Ѽ)
        return self.omega_shape()

    def yat(self, depth=None, upturn=None) -> Shape:  # Ѣ
        return self.soft_crossed(True)

    def iotified_e(self, depth=None, upturn=None) -> Shape:  # Ѥ
        return self.iotified(self.ukrainian_ie(), self.crossbar_mid)

    def little_yus(self, depth=None, upturn=None) -> Shape:  # Ѧ: A with a stem inside
        return self.stem_under_bar(self.a_wide)

    def stem_under_bar(self, A: Shape) -> Shape:
        """Ѧ ѧ: a stem from A's bar down to the baseline, in the middle."""
        v, cut = self.stem, self.cut
        cx = bbox(A)[2] / 2
        y_bar = crossings_v(A, cx)[0]
        return [*A, rect(cx - v / 2, 0, cx + v / 2, y_bar + 2, bl=cut, br=cut)]

    def iotified_little_yus(self, depth=None, upturn=None) -> Shape:  # Ѩ
        y_join = crossings_v(self.a_wide, bbox(self.a_wide)[2] / 2)[0] + self.bar / 2
        return self.iotified(self.little_yus(), y_join)

    def big_yus(self, depth=None, upturn=None) -> Shape:
        """Ѫ: a ▽ standing on a bar, a centre stem and splayed legs."""
        v, cap, t, cut = self.stem, self.cap, self.bar, self.cut
        w = self.width * 1.1 + v * 1.6
        cx = w / 2
        yb0, yb1 = self.big_yus_bar - t / 2, self.big_yus_bar + t / 2
        outer = make_clockwise([(0, cap), (w, cap), (cx, yb0)])

        def inset(p, q, d):  # the line p→q moved d inwards (into this clockwise triangle)
            dx, dy = q[0] - p[0], q[1] - p[1]
            length = math.hypot(dx, dy)
            nx, ny = dy / length, -dx / length
            return (p[0] + nx * d, p[1] + ny * d), (q[0] + nx * d, q[1] + ny * d)

        # the counter: top edge t down, slanted edges v in
        top = ((0, cap - t), (w, cap - t))
        left = inset((cx, yb0), (0, cap), v * 1.05)
        right = inset((w, cap), (cx, yb0), v * 1.05)
        a, b, apex = _line_meet(top, left), _line_meet(top, right), _line_meet(left, right)
        shape = [outer]
        if apex[1] < cap - t - v * 0.5:
            hole = intersect([make_clockwise([a, b, apex])], [rect(-10, yb1, w + 10, cap)])
            shape = subtract(shape, hole)
        legs = cut_stroke(
            (cx - v * 1.7, yb0), (v * 0.6, 0), v * 1.05, (0, 0, cx, yb0 + 1)
        ) + cut_stroke((cx + v * 1.7, yb0), (w - v * 0.6, 0), v * 1.05, (cx, 0, w, yb0 + 1))
        return [
            *shape,
            rect(0, yb0, w, yb1, bl=cut, br=cut),
            rect(cx - v / 2, 0, cx + v / 2, yb0 + 1, bl=cut, br=cut),
            *legs,
        ]

    def iotified_big_yus(self, depth=None, upturn=None) -> Shape:  # Ѭ
        return self.iotified(self.big_yus(), self.big_yus_bar)

    def ze_with_descender(self, depth=None, upturn=None) -> Shape:  # Ҙ (with caron: Ѯ)
        return self.ze() + self.under_mid(self.ze(), self._depth(depth))

    def psi(self, depth=None, upturn=None) -> Shape:  # Ѱ: the Greek Ψ
        return at_zero(self.read.contours_of(0x3A8))

    def fita(self, depth=None, upturn=None) -> Shape:  # Ѳ: the Greek Θ
        return at_zero(self.read.contours_of(0x398))

    def izhitsa(self, depth=None, upturn=None) -> Shape:  # Ѵ: V with a flag
        v, cap, t, cut, wV = self.stem, self.cap, self.bar, self.cut, self.latin_width["V"]
        return self.latin["V"] + [
            rect(wV - v * 0.9, cap - t, wV + self.width * 0.16, cap, tr=cut, br=cut)
        ]

    def uk(self, depth=None, upturn=None) -> Shape:  # Ѹ: O and y
        y = at_zero(self.contours("y"))
        return self.latin["O"] + move(y, self.width_O + self.read.lsb("y") + self.sb_round * 0.6, 0)

    def round_omega(self, depth=None, upturn=None) -> Shape:  # Ѻ: O with a short stroke on top
        v, cap, t, cut, wO = self.stem, self.cap, self.bar, self.cut, self.width_O
        stroke = rect(
            wO / 2 - v * 0.4, cap - t - cap * 0.1, wO / 2 + v * 0.4, cap - t + 1, bl=cut, br=cut
        )
        return [*self.latin["O"], stroke]

    def ot(self, depth=None, upturn=None) -> Shape:  # Ѿ: Ѡ with a small т on top
        v, cap, W = self.stem, self.cap, self.width
        te_width = min(W * 0.45, W * 1.42 - 2 * v - W * 0.24)
        return self.omega_shape(0.48) + self.te(W * 0.71, cap * 0.62, cap * 1.14, te_width)

    def koppa(self, depth=None, upturn=None) -> Shape:  # Ҁ: C with a stem down
        v, cap, cut = self.stem, self.cap, self.cut
        return [*self.latin["C"], rect(0, -self._depth(depth), v, cap * 0.35, bl=cut, br=cut)]

    def i_with_tail(self, depth=None, upturn=None) -> Shape:  # Ҋ (with breve)
        return self.i() + self.tail(self.width, self._depth(depth), True)

    def semisoft_sign(self, depth=None, upturn=None) -> Shape:  # Ҍ
        return self.soft_crossed(False)

    def er_with_tick(self, depth=None, upturn=None) -> Shape:  # Ҏ
        P = at_zero(self.contours("P"))
        return self.tick(P, crossings_v(P, bbox(P)[2] * 0.6)[0], self.outer_cut)

    def ghe_with_stroke(self, depth=None, upturn=None) -> Shape:  # Ғ
        v, t, ym, W = self.stem, self.bar, self.crossbar_mid, self.width
        flag = W * 0.18
        return move(self.ghe(), flag, 0) + [
            self.block(0, ym - t / 2, flag + v + W * 0.32, ym + t / 2)
        ]

    def ghe_with_middle_hook(self, depth=None, upturn=None) -> Shape:  # Ҕ
        W = self.width
        return self.ghe() + self.arch(0, W, self.cap * 0.52) + self.hook(W, self._depth(depth))

    def zhe_with_descender(self, depth=None, upturn=None) -> Shape:  # Җ
        return self.zhe() + self.under_foot(self.zhe(), self._depth(depth))

    def ka_with_descender(self, depth=None, upturn=None) -> Shape:  # Қ
        K = self.latin["K"]
        return K + self.under_foot(K, self._depth(depth))

    def ka_with_vertical_stroke(self, depth=None, upturn=None) -> Shape:  # Ҝ
        return self.vertical_stroke_on_k(self.latin["K"], self.cap)

    def vertical_stroke_on_k(self, K: Shape, cap: float) -> Shape:
        """Ҝ ҝ: K (cap high) with a short vertical stroke through its upper arm. The arms
        move out from the stem (a short neck joins them back), so the stroke
        stands clear of the stem and of the leg in every weight: on the plain
        K it sat where the arm meets the stem, a stub in the Regular and a
        blot in the Bold."""
        v = self.stem
        stem = intersect(K, [rect(-1, -1, v, cap + 1)])
        arms = subtract(K, [rect(-1, -1, v, cap + 1)])
        ys = crossings_v(K, v + 1)
        shift = v * KA_SHIFT
        neck = rect(v - 1, ys[0], v + shift + 1, ys[-1])
        arms = move(arms, shift, 0)
        w = v * KA_STROKE
        # Where the arm is thin enough (Regular, Medium), the stroke crosses
        # its middle and runs on past both edges, as high on the arm as it
        # needs to stay clear of the leg below.
        run = cap * 0.12
        for k in range(8):
            x = sum(crossings_h(arms, cap * (0.72 + 0.02 * k))[-2:]) / 2
            ys = crossings_v(arms, x)
            upper = ys[-1]
            lower = max((y for y in ys[:-1] if y < upper - 1), default=upper)
            if upper + run > cap:
                break
            if not any(
                _ink_between(arms, xx, lower - run - 1, lower - run * 0.6)
                for xx in (x - w / 2, x, x + w / 2)
            ):
                stroke = self.block(x - w / 2, lower - run, x + w / 2, upper + run)
                return union([*stem, neck, *arms, stroke])
        # In the heavy weights the arm is too wide, and the notch under it
        # too narrow, for that: the stroke stands on the arm and rises from
        # it to the cap height, clear of the stem and of the arm's top.
        x = v + shift + w / 2
        while crossings_v(arms, x - w / 2)[-1:] < [cap * KA_TICK]:
            x += 1
        ys = crossings_v(arms, x + w / 2)
        bottom = max((y for y in ys[:-1] if y < ys[-1] - 1), default=ys[0]) + 1
        return union([*stem, neck, *arms, self.block(x - w / 2, bottom, x + w / 2, cap)])

    def ka_with_stroke(self, depth=None, upturn=None) -> Shape:
        """Ҟ: K with a bar across the stem. The bar stops short of the arm
        (by half a stem at least): where it touched it, the Bold closed a
        speck of a hole under it."""
        v, cap, t, W = self.stem, self.cap, self.bar, self.width
        y = cap * 0.8
        K = move(self.latin["K"], W * 0.18, 0)
        arm = min(x for x in crossings_h(K, y - t / 2) if x > W * 0.18 + v + 1)
        end = min(W * 0.36 + v, arm - v * 0.5)
        return K + [self.block(0, y - t / 2, max(end, W * 0.18 + v), y + t / 2)]

    def bashkir_ka(self, depth=None, upturn=None) -> Shape:  # Ҡ
        v, cap, t, cut, W = self.stem, self.cap, self.bar, self.cut, self.width
        return move(self.latin["K"], W * 0.3, 0) + [
            rect(0, cap - t, W * 0.3 + v, cap, bl=cut, tl=cut)
        ]

    def en_with_descender(self, depth=None, upturn=None) -> Shape:  # Ң
        return self.latin["H"] + self.tail(self.width, self._depth(depth))

    def en_ghe(self, depth=None, upturn=None) -> Shape:  # Ҥ
        v, cap, t, cut, W = self.stem, self.cap, self.bar, self.cut, self.width
        return self.latin["H"] + [rect(W - v, cap - t, W + W * 0.45, cap, tr=cut, br=cut)]

    def pe_middle_shoulder(self) -> tuple[float, Shape]:
        """Ҧ ҧ: the shoulder out of П's right stem (where it ends, its shape)."""
        v, W = self.stem, self.width
        x_end = W - v + max(W * 0.72, 2 * v + W * 0.4)
        return x_end, self.arch(W - v, x_end, self.cap * 0.5)

    def pe_with_middle_hook(self, depth=None, upturn=None) -> Shape:  # Ҧ
        x_end, shoulder = self.pe_middle_shoulder()
        return self.pe() + shoulder + self.hook(x_end, self._depth(depth))

    def abkhasian_ha(self, depth=None, upturn=None) -> Shape:  # Ҩ
        return self.ha_arc(self.latin["O"], self.width_O, self.cap, self.outer_cut, self.inner_cut)

    def ha_arc(self, bowl: Shape, wO: float, height: float, R: float, r: float) -> Shape:
        """Ҩ ҩ: as in the Unicode chart's reference glyph, a stroke that comes
        down on the left, turns at the baseline and closes into a loop (O):
        here a stem and a bar into O's bottom, open above, cut at 45° like O."""
        v, cut = self.stem, self.cut
        ys = crossings_v(bowl, wO / 2)
        bottom = ys[1] - ys[0]  # thickness of O's bottom
        a = v + max(wO * 0.24, v * 0.8)  # the stroke and the opening over the bar
        arc = union(
            [
                rect(0, 0, v, height, tl=cut, tr=cut),
                rect(0, 0, a + R + 1, bottom),
                # the opening's bottom corner, cut like O's counter
                make_clockwise([(v - 1, bottom - 1), (v + r, bottom - 1), (v - 1, bottom + r + 1)]),
            ]
        )
        # its outer corner, cut like O's
        arc = subtract(arc, [make_clockwise([(-1, R), (-1, -1), (R + 1, -1)])])
        return [*move(bowl, a, 0), *arc]

    def es_with_descender(self, depth=None, upturn=None) -> Shape:  # Ҫ
        C = self.latin["C"]
        return C + self.under_mid(C, self._depth(depth))

    def te_with_descender(self, depth=None, upturn=None) -> Shape:  # Ҭ
        x = self.latin_width["T"] / 2 + self.stem / 2
        return self.latin["T"] + self.tail(x, self._depth(depth))

    def straight_u_with_stroke(self, depth=None, upturn=None) -> Shape:  # Ұ
        cap, t, W, wY = self.cap, self.bar, self.width, self.latin_width["Y"]
        y = cap * 0.3
        return [
            *self.latin["Y"],
            self.block(wY / 2 - W * 0.3, y - t / 2, wY / 2 + W * 0.3, y + t / 2),
        ]

    def ha_with_descender(self, depth=None, upturn=None) -> Shape:  # Ҳ
        X = self.latin["X"]
        return X + self.under_foot(X, self._depth(depth))

    def te_tse(self, depth=None, upturn=None) -> Shape:  # Ҵ
        v, cap, t, cut, W = self.stem, self.cap, self.bar, self.cut, self.width
        flag = rect(0, cap - t, W * 0.32 + v, cap, tl=cut, bl=cut)
        return [flag, *move(self.tse(self._depth(depth)), W * 0.32, 0)]

    def che_with_descender(self, depth=None, upturn=None) -> Shape:  # Ҷ
        return self.che() + self.tail(self.width, self._depth(depth))

    def che_with_vertical_stroke(self, depth=None, upturn=None) -> Shape:  # Ҹ
        v, cap, t, W = self.stem, self.cap, self.bar, self.width
        y = cap * 0.34
        return [
            *self.che(),
            self.block(W / 2 - v * 0.375, y - t * 0.7, W / 2 + v * 0.375, y + t * 2.4),
        ]

    def shha(self, depth=None, upturn=None) -> Shape:  # Һ
        return [self.block(0, 0, self.stem, self.cap), *self.arch(0, self.width, self.cap * 0.6)]

    def abkhasian_che(self, depth=None, upturn=None) -> Shape:  # Ҽ: e with a bar out to the left
        v, t, cut, ym, W = self.stem, self.bar, self.cut, self.crossbar_mid, self.width
        bar = rect(0, ym - t / 2, W * 0.2 + v, ym + t / 2, bl=cut, tl=cut)
        return [*move(self.e_cap(), W * 0.2, 0), bar]

    def abkhasian_che_with_descender(self, depth=None, upturn=None) -> Shape:  # Ҿ
        C = move(self.latin["C"], self.width * 0.2, 0)
        return self.abkhasian_che() + self.under_mid(C, self._depth(depth))

    def ka_with_hook(self, depth=None, upturn=None) -> Shape:
        """Ӄ: a stem, the upper arm of K, and a shoulder that hooks under."""
        v, cap, t, W = self.stem, self.cap, self.bar, self.width
        K = self.latin["K"]
        high = crossings_h(K, cap * 0.95)[-2:]
        low = crossings_h(K, cap * 0.62)[-2:]

        def arm_edge(i, y):  # edge i of the arm at height y
            return low[i] + (high[i] - low[i]) * (y - cap * 0.62) / (cap * 0.33)

        ya = cap * 0.44
        arm = make_clockwise(
            [
                (arm_edge(0, ya - t), ya - t),
                (arm_edge(0, cap), cap),
                (arm_edge(1, cap), cap),
                (arm_edge(1, ya - t), ya - t),
            ]
        )
        arm = intersect([arm], [rect(v / 2, ya - t, self.latin_width["K"] + 50, cap)])
        x_end = W * 0.98
        return [
            self.block(0, 0, v, cap),
            *arm,
            *self.arch(0, x_end, ya),
            *self.hook(x_end, self._depth(depth)),
        ]

    def el_with_tail(self, depth=None, upturn=None) -> Shape:  # Ӆ
        return self.el() + self.tail(self.el_inset + self.width, self._depth(depth), True)

    def en_with_hook(self, depth=None, upturn=None) -> Shape:  # Ӈ
        return self.latin["H"] + self.hook(self.width, self._depth(depth))

    def en_with_tail(self, depth=None, upturn=None) -> Shape:  # Ӊ
        return self.latin["H"] + self.tail(self.width, self._depth(depth), True)

    def khakassian_che(self, depth=None, upturn=None) -> Shape:  # Ӌ
        return self.che() + self.tail_left(self.width - self.stem, self._depth(depth))

    def em_with_tail(self, depth=None, upturn=None) -> Shape:  # Ӎ
        return self.latin["M"] + self.tail(self.latin_width["M"], self._depth(depth), True)

    def schwa(self, depth=None, upturn=None) -> Shape:  # Ә: e_cap turned upside down
        return rotate(self.e_cap(), 180, self.width_C / 2, self.cap / 2)

    def abkhasian_dze(self, depth=None, upturn=None) -> Shape:
        """Ӡ: a flat top, a diagonal, and a clean lower bowl."""
        v, cap, t, cut, R, r = (
            self.stem,
            self.cap,
            self.bar,
            self.cut,
            self.outer_cut,
            self.inner_cut,
        )
        three = at_zero(self.contours("3"))
        w = bbox(three)[2]
        top_bar = crossings_v(three, w * 0.6)[3]
        # the left end of 3's middle bar, and the top of its lower-left end
        xb = min(x for c in three for x, y in c if top_bar - t < y < top_bar and x > v)
        y_end = crossings_v(three, v / 2)[1]
        lower = subtract(
            [rect(0, 0, w, top_bar, bl=R, br=R, tr=R)],
            [
                rect(v, t, w - v, top_bar - t, r, r, r, 0),
                rect(-1, y_end, w - v, top_bar - t),
                rect(-1, top_bar - t - 1, xb, top_bar + 1),
            ],
        )
        p0, p1 = (w - v * 0.55, cap - t), (xb + v * 0.2, top_bar - t / 2)
        diagonal = cut_stroke(p0, p1, v * 1.1, (-10, top_bar - t, w, cap - t / 2))
        return [*lower, *diagonal, rect(v * 0.2, cap - t, w, cap, tl=cut, tr=cut, bl=cut)]

    def barred_o(self, depth=None, upturn=None) -> Shape:  # Ө
        v, t, ym, wO = self.stem, self.bar, self.crossbar_mid, self.width_O
        return [*self.latin["O"], rect(v / 2, ym - t / 2, wO - v / 2, ym + t / 2)]

    def ghe_with_descender(self, depth=None, upturn=None) -> Shape:  # Ӷ
        return self.ghe() + self.tail(self.stem, self._depth(depth))

    def ghe_with_stroke_and_hook(self, depth=None, upturn=None) -> Shape:  # Ӻ
        return self.ghe_with_stroke() + self.hook_right(self.width * 0.18, self._depth(depth))

    def ha_with_hook(self, depth=None, upturn=None) -> Shape:  # Ӽ
        X = self.latin["X"]
        return X + self.hook_foot(X, self._depth(depth))

    def ha_with_stroke(self, depth=None, upturn=None) -> Shape:  # Ӿ
        cap, t, wX = self.cap, self.bar, self.latin_width["X"]
        return [
            *self.latin["X"],
            self.block(wX * 0.16, cap / 2 - t / 2, wX * 0.84, cap / 2 + t / 2),
        ]
