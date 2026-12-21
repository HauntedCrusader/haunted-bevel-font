"""Builders for the capitals of the Cyrillic Supplement (U+0500–052F): the
Komi (Molodtsov) letters and the letters with hooks and descenders for
Abkhaz, Chukchi, Khanty and others.

Named after the Unicode names and called with (depth, upturn), like the
other capitals.
"""

from functools import cached_property

from ..geometry import (
    Shape,
    bbox,
    crossings_h,
    crossings_v,
    cut_stroke,
    intersect,
    mirror_h,
    move,
    polyline,
    rect,
    subtract,
    union,
)
from .metrics import at_zero


class SupplementCapitals:
    """Mixed into Letters (alphabet.py), next to Parts and the other capitals."""

    @cached_property
    def soft_turned(self) -> Shape:
        """Ь turned around (the Komi De)."""
        return at_zero(mirror_h(self.soft, self.width_soft / 2))

    def middle_hook(self, x_stem) -> tuple[float, Shape]:
        """A shoulder out of a stem at mid height that hooks under (Ԡ Ԣ):
        (where it ends, its shape)."""
        x_end = x_stem + max(self.width * 0.72, 2 * self.stem + self.width * 0.4)
        return x_end, self.arch(x_stem, x_end, self.cap * 0.5)

    @property
    def _ze_bowl(self) -> list[float]:
        """The two edges of the right side of З's lower bowl."""
        return crossings_h(self.ze(), self.cap * 0.2)[-2:]

    # ---- the letters ----

    def komi_de(self, depth=None, upturn=None) -> Shape:  # Ԁ
        return self.soft_turned

    def komi_dje(self, depth=None, upturn=None) -> Shape:  # Ԃ
        return self.soft_turned + self.hook_up(self.width_soft)

    def komi_zje(self, depth=None, upturn=None) -> Shape:  # Ԅ
        R, t = self.outer_cut, self.bar
        x0, x1 = self._ze_bowl
        return self.ze() + [rect(x0, 0, x1, R + t), rect(x1 - R - 1, 0, x1, t)] + self.hook_up(x1)

    def komi_dzje(self, depth=None, upturn=None) -> Shape:  # Ԇ
        R, t, cut = self.outer_cut, self.bar, self.cut
        x0, x1 = self._ze_bowl
        return [
            *self.ze(),
            rect(x0, -self._depth(depth), x1, R + t, bl=cut, br=cut),
            rect(x1 - R - 1, 0, x1, t),
        ]

    def komi_lje(self, depth=None, upturn=None) -> Shape:  # Ԉ
        return self.el() + self.hook_up(self.el_inset + self.width)

    def komi_nje(self, depth=None, upturn=None) -> Shape:  # Ԋ
        return self.latin["H"] + self.hook_up(self.width)

    def komi_sje(self, depth=None, upturn=None) -> Shape:  # Ԍ
        v, cap, t, cut, r = self.stem, self.cap, self.bar, self.cut, self.inner_cut
        ym, wC = self.crossbar_mid, self.width_C
        x0, x1 = crossings_h(self.latin["C"], cap * 0.25)[-2:]  # C's lower terminal
        upper = subtract(self.latin["C"], [rect(x0 - r - 1, ym + t / 2, wC + 1, cap + 1)])
        return upper + [
            rect(x0 - r - 2, cap - t, wC - v * 0.2, cap, tr=cut, br=cut),
            rect(x0, cap * 0.2, x1, ym + t / 2, tl=cut, tr=cut),
        ]

    def komi_tje(self, depth=None, upturn=None) -> Shape:  # Ԏ
        return self.latin["T"] + self.hook_up(self.latin_width["T"] / 2 + self.stem / 2)

    def reversed_ze(self, depth=None, upturn=None) -> Shape:  # Ԑ
        width_3 = bbox(at_zero(self.contours("3")))[2]
        return at_zero(mirror_h(self.ze(), width_3 / 2))

    def el_with_hook(self, depth=None, upturn=None) -> Shape:  # Ԓ
        return self.el() + self.hook(self.el_inset + self.width, self._depth(depth))

    def lha(self, depth=None, upturn=None) -> Shape:  # Ԕ: Л joined to X
        v, cap, t = self.stem, self.cap, self.bar
        w = self.el_inset + self.width * 0.55
        el = subtract(self.el(width=w), [rect(w - v - 1, -1, w + 1, cap - t)])
        return el + move(self.latin["X"], w - v * 0.6, 0)

    def rha(self, depth=None, upturn=None) -> Shape:  # Ԗ: P with a leg
        v = self.stem
        P = at_zero(self.contours("P"))
        w = bbox(P)[2]
        y_bowl = crossings_v(P, w * 0.6)[0]
        return P + cut_stroke(
            (v * 0.5, y_bowl + v * 0.5), (w * 0.95, 0), v * 1.05, (0, 0, w + v, y_bowl)
        )

    def yae(self, depth=None, upturn=None) -> Shape:  # Ԙ: Я joined to the bars of E
        v, cap = self.stem, self.cap
        E = at_zero(self.contours("E"))
        bars = subtract(E, [rect(-1, -1, v + 0.5, cap + 1)])  # E without its stem
        ya = at_zero(self.ya())
        return ya + move(bars, bbox(ya)[2] - v, 0)

    def aleut_ka(self, depth=None, upturn=None) -> Shape:  # Ԟ
        return self.stroke_across_arm(self.latin["K"], self.cap)

    def stroke_across_arm(self, K: Shape, cap: float) -> Shape:
        """Ԟ ԟ: K with a short stroke across its upper arm near the stem, at
        45° down to the right (as in the Unicode chart's reference glyph). It
        crosses the arm at its middle and runs on past both edges by `run`,
        as low on the arm as it can while clear of the stem and the leg. In
        the heavy weights the arms move out from the stem (as in Ҝ) when
        there is no room."""
        v = self.stem
        t = min(self.bar, v * 0.5)  # a light stroke, as in the reference
        run = max(t, cap * 0.08)
        d = (2**-0.5, -(2**-0.5))  # down to the right

        def inside(shape, x, y):
            return sum(1 for xx in crossings_h(shape, y) if xx < x) % 2 == 1

        def exit_from(shape, p, sign):
            k = 0.0
            while inside(shape, p[0] + sign * d[0] * k, p[1] + sign * d[1] * k):
                k += 1
            return k

        for shift in (0, v * 0.4, v * 0.8, v * 1.2, v * 1.6, v * 2.0):
            stem = intersect(K, [rect(-1, -1, v, cap + 1)])
            arms = move(subtract(K, [rect(-1, -1, v, cap + 1)]), shift, 0)
            ys = crossings_v(K, v + 1)
            body = union([*stem, rect(v - 1, ys[0], v + shift + 1, ys[-1]), *arms])
            for k in range(18):
                y = cap * (0.45 + 0.025 * k)
                xs = crossings_h(arms, y)
                if len(xs) < 2:
                    continue
                p = ((xs[-2] + xs[-1]) / 2, y)
                inner_up, inner_down = exit_from(arms, p, -1), exit_from(arms, p, 1)
                if inner_down > inner_up * 1.5 + 2:  # it went on into the leg
                    continue
                up, down = inner_up + run, inner_down + run
                a = (p[0] - d[0] * up, p[1] - d[1] * up)
                b = (p[0] + d[0] * down, p[1] + d[1] * down)
                # both ends, and both sides of the stroke there, clear of the
                # rest of the letter (by half the stroke)
                n = (-d[1], d[0])  # across the stroke
                side = t
                ends = [
                    (q[0] + d[0] * along + n[0] * across, q[1] + d[1] * along + n[1] * across)
                    for q, sign in ((a, -1), (b, 1))
                    for along in (sign * t * 0.5, -sign * run * 0.6)
                    for across in (-side, 0, side)
                ]
                if a[1] + t / 2 > cap or a[0] - t < v + 1:
                    continue
                if any(inside(body, x, yy) for x, yy in ends):
                    continue
                return union([*body, *polyline([a, b], t)])
        raise ValueError("Ԟ: no place for the stroke")

    def el_with_middle_hook(self, depth=None, upturn=None) -> Shape:  # Ԡ
        x_end, shoulder = self.middle_hook(self.el_inset + self.width - self.stem)
        return self.el() + shoulder + self.hook(x_end, self._depth(depth))

    def en_with_middle_hook(self, depth=None, upturn=None) -> Shape:  # Ԣ
        x_end, shoulder = self.middle_hook(self.width - self.stem)
        return self.latin["H"] + shoulder + self.hook(x_end, self._depth(depth))

    def pe_with_descender(self, depth=None, upturn=None) -> Shape:  # Ԥ
        return self.pe() + self.tail(self.width, self._depth(depth))

    def shha_with_descender(self, depth=None, upturn=None) -> Shape:  # Ԧ
        return self.shha() + self.tail(self.width, self._depth(depth))

    def en_with_left_hook(self, depth=None, upturn=None) -> Shape:  # Ԩ
        return self.latin["H"] + self.hook(self.stem, self._depth(depth))

    def dzzhe(self, depth=None, upturn=None) -> Shape:
        """Ԫ: Ж on Д's feet. The base stays clear of Ж's legs (by 0.35 stem);
        in the heavy weights it gets narrower and so do its feet, which
        otherwise ran into the legs and left slivers of holes between them."""
        return self.on_de_feet(self.zhe(), self._depth(depth))

    def on_de_feet(self, zhe: Shape, depth: float) -> Shape:
        """Ԫ ԫ: the base under Ж (or ж)."""
        v = self.stem
        mid = bbox(zhe)[2] / 2
        legs = min(abs(x - mid) for x in crossings_h(zhe, self.bar) if abs(x - mid) > v)
        half = min(max(self.width * 0.28, v * 1.45), legs - v * 0.35)
        foot = min(v, half - v * 0.225)
        return zhe + self.de_feet(mid - half, mid + half, depth, foot)

    def dche(self, depth=None, upturn=None) -> Shape:  # Ԭ: Ч on Д's feet
        v, W = self.stem, self.width
        x1 = W + v * 0.6
        return self.che() + self.de_feet(x1 - max(W * 0.55, v * 2.9), x1, self._depth(depth))

    def el_with_descender(self, depth=None, upturn=None) -> Shape:  # Ԯ
        return self.el() + self.tail(self.el_inset + self.width, self._depth(depth))
