"""Builders for the lowercase letters with a form of their own (most
lowercase letters are small capitals instead: see Parts.small_cap), and for
the signs: the thousands sign and the combining marks of Church Slavonic.

Named after the letter's Unicode name with `_l` (б is CYRILLIC SMALL LETTER
BE: be_l). They take no arguments: they are drawn at the x-height directly.
"""

import math
from functools import cached_property

from ..geometry import (
    Shape,
    area,
    bbox,
    counter,
    crossings_v,
    embolden_xy,
    mirror_h,
    mirror_v,
    move,
    polyline,
    rect,
    rotate,
    scale_xy,
)
from .metrics import at_zero, corner_cut


class LowercaseForms:
    """Mixed into Letters (alphabet.py), next to Parts and the capitals."""

    @cached_property
    def latin_l(self) -> dict[str, Shape]:
        """Latin lowercase letters reused by the Cyrillic ones, at x = 0."""
        return {ch: at_zero(self.contours(ch)) for ch in "oxcepvydh"}

    @cached_property
    def latin_l_width(self) -> dict[str, float]:
        return {ch: bbox(shape)[2] for ch, shape in self.latin_l.items()}

    @cached_property
    def o_cuts(self) -> tuple[float, float]:
        """The corner cuts of o: (outline, counter)."""
        o = self.contours("o")
        return (
            corner_cut(max(o, key=lambda c: abs(area(c)))),
            corner_cut(min(o, key=lambda c: abs(area(c)))),
        )

    def hanging(self, shape: Shape) -> Shape:
        """A capital made narrower and hanging from the x-height below the
        baseline (ү, ӡ)."""
        xh, desc = self.xh, self.desc
        squeezed = scale_xy(shape, self.small_x, (xh - desc) / self.cap)
        return move(embolden_xy(squeezed, self.thicken_x, 0), 0, desc)

    # ---- the basic alphabet ----

    @property
    def _el_l_inset(self) -> float:
        return self.el_inset * self.small_x

    def el_l(self) -> Shape:  # л: Л drawn at the x-height (not scaled, so its leg stays at 45°)
        inset = self._el_l_inset
        return self.el(height=self.xh, inset=inset, width=inset + self.width_n)

    def lje_l(self) -> Shape:  # љ
        inset = self._el_l_inset
        w = inset + self.width_n * 0.86
        el = self.el(height=self.xh, inset=inset, width=w)
        return el + move(self.small_cap(self.soft), w - self.stem, 0)

    def be_l(self) -> Shape:  # б: the bowl of o, a stem rising to the ascender and a flag
        v, t, cut, xh, asc = self.stem, self.bar, self.cut, self.xh, self.asc
        o = self.contours("o")
        bo = bbox(o)
        R = self.o_cuts[0]
        return [
            *o,
            rect(bo[0], xh / 2, bo[0] + v, asc, tl=R, bl=cut),
            rect(bo[0], asc - t, bo[2] - v * 0.2, asc, tl=R, tr=cut, br=cut),
        ]

    def ef_l(self) -> Shape:  # ф: a wide bowl and a stem from the descender to the ascender
        v, t, xh = self.stem, self.bar, self.xh
        bo = bbox(self.contours("o"))
        w = (bo[2] - bo[0]) * 1.36
        R, r = self.o_cuts
        return [
            rect(0, 0, w, xh, R, R, R, R),
            counter(v, t, w - v, xh - t, r, r, r, r),
            self.block(w / 2 - v / 2, self.desc, w / 2 + v / 2, self.asc),
        ]

    def _c_with_bar(self, reversed_: bool) -> Shape:
        """є (э: mirrored): c with e's bar reaching two thirds across. Drawn
        on the lowercase c, not scaled down from Є Э: thickening the scaled
        capital closed both openings in the Bold (the letter read as в)."""
        v, cut = self.stem, self.cut
        c, wc = self.latin_l["c"], self.latin_l_width["c"]
        y0, y1 = self._e_bar
        shape = [*c, rect(v / 2, y0, wc * 0.68, y1, tr=cut, br=cut)]
        return mirror_h(shape, wc / 2) if reversed_ else shape

    def e_reversed_l(self) -> Shape:  # э
        return self._c_with_bar(True)

    def ukrainian_ie_l(self) -> Shape:  # є
        return self._c_with_bar(False)

    def iotified_e_l(self) -> Shape:  # ѥ: і joined by a bar to є
        return self.iotified(self.ukrainian_ie_l(), sum(self._e_bar) / 2, height=self.xh)

    def dje_l(self) -> Shape:  # ђ: ħ whose right leg hooks below the baseline
        h_bar = self.contours("ħ")
        return h_bar + self.hook(bbox(h_bar)[2], self.tail_depth_l)

    # ---- Cyrillic Extended ----

    def soft_crossed_l(self, long_bar: bool) -> Shape:
        """ѣ ҍ: the stem rises to the ascender and the bar crosses it."""
        v, t, cut, xh, asc = self.stem, self.bar, self.cut, self.xh, self.asc
        flag = self.width * (0.3 if long_bar else 0.2) * self.small_x
        y = (xh + asc) / 2
        bowl = self.small_cap(self.soft)
        reach = self.width_n * 0.3 if long_bar else flag
        return move(bowl, flag - bbox(bowl)[0], 0) + [
            rect(flag, xh - t, flag + v, asc, tl=cut, tr=cut),
            self.block(0, y - t / 2, flag + v + reach, y + t / 2),
        ]

    def yat_l(self) -> Shape:  # ѣ
        return self.soft_crossed_l(True)

    def semisoft_sign_l(self) -> Shape:  # ҍ
        return self.soft_crossed_l(False)

    def psi_l(self) -> Shape:  # ѱ: the Greek ψ
        return at_zero(self.read.contours_of(0x3C8))

    def _o_bar(self, short: bool) -> Shape:
        """ө: a bar across o; ѳ: a short bar clear of the sides (as in θ)."""
        v, t, cut, xh, wo = self.stem, self.bar, self.cut, self.xh, self.latin_l_width["o"]
        inset = v + (wo - 2 * v) * 0.2 if short else v / 2
        cuts = (cut,) * 4 if short else ()
        return [rect(inset, xh / 2 - t / 2, wo - inset, xh / 2 + t / 2, *cuts)]

    def fita_l(self) -> Shape:  # ѳ
        return self.latin_l["o"] + self._o_bar(True)

    def izhitsa_l(self) -> Shape:  # ѵ: v with a flag
        v, t, cut, xh, wv = self.stem, self.bar, self.cut, self.xh, self.latin_l_width["v"]
        return self.latin_l["v"] + [
            rect(wv - v * 0.9, xh - t, wv + self.width_n * 0.16, xh, tr=cut, br=cut)
        ]

    def uk_l(self) -> Shape:  # ѹ: o and y
        x = self.latin_l_width["o"] + self.read.lsb("y") + self.read.rsb("o") * 0.6
        return self.latin_l["o"] + move(self.latin_l["y"], x, 0)

    def round_omega_l(self) -> Shape:  # ѻ
        v, t, cut, xh, wo = self.stem, self.bar, self.cut, self.xh, self.latin_l_width["o"]
        stroke = rect(
            wo / 2 - v * 0.4, xh - t - xh * 0.1, wo / 2 + v * 0.4, xh - t + 1, bl=cut, br=cut
        )
        return [*self.latin_l["o"], stroke]

    def koppa_l(self) -> Shape:  # ҁ
        v, cut, xh = self.stem, self.cut, self.xh
        return [*self.latin_l["c"], rect(0, -self.tail_depth_l, v, xh * 0.35, bl=cut, br=cut)]

    def er_with_tick_l(self) -> Shape:  # ҏ
        return self.tick(self.latin_l["p"], 0, self.o_cuts[0])

    def abkhasian_ha_l(self) -> Shape:  # ҩ
        R, r = self.o_cuts
        return self.ha_arc(self.latin_l["o"], self.latin_l_width["o"], self.xh, R, r)

    def aleut_ka_l(self) -> Shape:  # ԟ: the stroke drawn on к, not scaled with Ԟ
        return self.stroke_across_arm(at_zero(self.small_cap(self.latin["K"])), self.xh)

    def es_with_descender_l(self) -> Shape:  # ҫ
        c = self.latin_l["c"]
        return c + self.under_mid(c, self.tail_depth_l)

    def straight_u_l(self) -> Shape:  # ү: the capital Y hanging from the x-height
        return self.hanging(self.latin["Y"])

    def straight_u_with_stroke_l(self) -> Shape:  # ұ
        t, wn = self.bar, self.width_n
        shape = self.straight_u_l()
        b = bbox(shape)
        cx = (b[0] + b[2]) / 2
        return [
            *shape,
            self.block(cx - wn * 0.28, -t * 0.2 - t / 2, cx + wn * 0.28, -t * 0.2 + t / 2),
        ]

    @property
    def _a_wide_l(self) -> Shape:
        """ѧ ѩ: the A of Ѧ as a small capital, without its stem."""
        return at_zero(self.small_cap(self.a_wide))

    def little_yus_l(self) -> Shape:  # ѧ: the stem drawn on the small A (scaling Ѧ filled its gaps)
        return self.stem_under_bar(self._a_wide_l)

    def iotified_little_yus_l(self) -> Shape:  # ѩ
        A = self._a_wide_l
        y_join = crossings_v(A, bbox(A)[2] / 2)[0] + self.bar / 2
        return self.iotified(self.little_yus_l(), y_join, height=self.xh)

    def ka_with_vertical_stroke_l(self) -> Shape:  # ҝ: the stroke drawn on к, not scaled with Ҝ
        return self.vertical_stroke_on_k(at_zero(self.small_cap(self.latin["K"])), self.xh)

    def ha_with_descender_l(self) -> Shape:  # ҳ
        x = self.latin_l["x"]
        return x + self.under_foot(x, self.tail_depth_l)

    @property
    def _e_bar(self) -> tuple[float, float]:
        """Bottom and top of e's bar."""
        we = self.latin_l_width["e"]
        ys = crossings_v(self.latin_l["e"], we / 2)
        if len(ys) >= 6:
            return ys[2], ys[3]
        return self.xh / 2 - self.bar / 2, self.xh / 2 + self.bar / 2

    @property
    def _e_bar_y(self) -> float:
        """Height of the middle of e's bar."""
        return sum(self._e_bar) / 2

    def abkhasian_che_l(self) -> Shape:  # ҽ: e with a bar out to the left
        v, t, cut, wn, y = self.stem, self.bar, self.cut, self.width_n, self._e_bar_y
        bar = rect(0, y - t / 2, wn * 0.2 + v, y + t / 2, bl=cut, tl=cut)
        return [*move(self.latin_l["e"], wn * 0.2, 0), bar]

    def abkhasian_che_with_descender_l(self) -> Shape:  # ҿ
        e = move(self.latin_l["e"], self.width_n * 0.2, 0)
        return self.abkhasian_che_l() + self.under_mid(e, self.tail_depth_l)

    def schwa_l(self) -> Shape:  # ә: e turned upside down
        return rotate(self.latin_l["e"], 180, self.latin_l_width["e"] / 2, self.xh / 2)

    def abkhasian_dze_l(self) -> Shape:  # ӡ: the capital, narrower, hanging below the baseline
        return self.hanging(self.abkhasian_dze())

    def barred_o_l(self) -> Shape:  # ө
        return self.latin_l["o"] + self._o_bar(False)

    def u_l(self) -> Shape:  # у is the Latin y (for ӯ ӱ ӳ)
        return self.latin_l["y"]

    def ha_with_hook_l(self) -> Shape:  # ӽ
        x = self.latin_l["x"]
        return x + self.hook_foot(x, self.tail_depth_l)

    def ha_with_stroke_l(self) -> Shape:  # ӿ
        t, xh, wx = self.bar, self.xh, self.latin_l_width["x"]
        return [
            *self.latin_l["x"],
            self.block(wx * 0.16, xh / 2 - t / 2, wx * 0.84, xh / 2 + t / 2),
        ]

    # ---- Cyrillic Supplement ----

    def komi_de_l(self) -> Shape:  # ԁ is the Latin d
        return self.latin_l["d"]

    def komi_dje_l(self) -> Shape:  # ԃ
        wd = self.latin_l_width["d"]
        return self.latin_l["d"] + self.hook_up(wd, self.xh * 0.32, self.width_n * 0.36)

    def dzzhe_l(self) -> Shape:  # ԫ: the base drawn under ж (scaling Ԫ closed its notches)
        return self.on_de_feet(at_zero(self.small_cap(self.zhe())), self.tail_depth_l)

    def shha_with_descender_l(self) -> Shape:  # ԧ: h with a tail
        return self.latin_l["h"] + self.tail(self.latin_l_width["h"], self.tail_depth_l)

    def _with_pointed_tail_l(self, capital: Shape) -> Shape:
        """The small capital with the pointed tail drawn afterwards, at the
        lowercase depth. Thickening the scaled-down letter would blunt the
        tail's point, and the Mono would then narrow the blunt end into a
        shallow slope (ӆ ӊ: a tail shorter than the others)."""
        body = self.small_cap(capital)
        return body + self.tail(bbox(body)[2], self.tail_depth_l, pointed=True)

    def _with_hook_l(self, capital: Shape) -> Shape:
        """The small capital with Ђ's hook drawn afterwards, at the lowercase
        depth: scaled with the letter, the hook came up to the baseline and
        closed the bowl over it in the heavy weights (ҕ ҧ ԡ ԣ)."""
        body = self.small_cap(capital)
        return body + self.hook(bbox(body)[2], self.tail_depth_l, reach=self.width_n * 0.25)

    def ghe_with_middle_hook_l(self) -> Shape:  # ҕ
        return self._with_hook_l(self.ghe() + self.arch(0, self.width, self.cap * 0.52))

    def pe_with_middle_hook_l(self) -> Shape:  # ҧ
        return self._with_hook_l(self.pe() + self.pe_middle_shoulder()[1])

    def el_with_middle_hook_l(self) -> Shape:  # ԡ
        shoulder = self.middle_hook(self.el_inset + self.width - self.stem)[1]
        return self._with_hook_l(self.el() + shoulder)

    def en_with_middle_hook_l(self) -> Shape:  # ԣ
        shoulder = self.middle_hook(self.width - self.stem)[1]
        return self._with_hook_l(self.latin["H"] + shoulder)

    def el_with_tail_l(self) -> Shape:  # ӆ
        return self._with_pointed_tail_l(self.el())

    def en_with_tail_l(self) -> Shape:  # ӊ
        return self._with_pointed_tail_l(self.latin["H"])

    # ---- signs ----

    def thousands_sign(self) -> Shape:  # ҂: a slanted stroke crossed by two short ones
        cap, v = self.cap, self.stem
        slash = polyline([(0, -cap * 0.12), (cap * 0.62, cap * 0.5)], v)
        k = cap * 0.13
        ticks = polyline(
            [(cap * 0.12 - k, cap * 0.0 + k), (cap * 0.12 + k, cap * 0.0 - k)], v * 0.9
        )
        ticks += polyline(
            [(cap * 0.3 - k, cap * 0.18 + k), (cap * 0.3 + k, cap * 0.18 - k)], v * 0.9
        )
        return slash + ticks

    # The combining marks have no width: they are drawn left of x = 0, over
    # the letter before them, at the height of the lowercase accents.

    @property
    def _mark_x(self) -> float:
        return -(self.read.advance("n")) / 2

    @property
    def _mark_y(self) -> float:
        return bbox(self.accents["acute_l"])[1]

    def titlo(self) -> Shape:  # ҃
        return move(self.accents["titlo_l"], self._mark_x, 0)

    def palatalization(self) -> Shape:  # ҄
        cx, y = self._mark_x, self._mark_y
        s = self.bar * 0.85
        return polyline(
            [(cx - s * 1.4, y + s * 0.5), (cx, y + s * 0.5), (cx + s * 1.2, y + s * 1.7)], s
        )

    def _quote_mark(self, codepoint) -> Shape:
        q = [list(c) for c in self.read.contours_of(codepoint)]
        b = bbox(q)
        return move(q, self._mark_x - (b[0] + b[2]) / 2, self._mark_y - b[1])

    def dasia_pneumata(self) -> Shape:  # ҅: the opening quote
        return self._quote_mark(0x2018)

    def psili_pneumata(self) -> Shape:  # ҆: the closing quote
        return self._quote_mark(0x2019)

    def pokrytie(self) -> Shape:  # ҇: the breve upside down
        breve = self.accents["breve_l"]
        b = bbox(breve)
        return move(mirror_v(breve, (b[1] + b[3]) / 2), self._mark_x, 0)

    def _circle_of_eight(self):
        """(dots, rays): 8 dots and 8 short rays in a circle around the
        middle of the x-height."""
        cx, cy, t = self._mark_x, self.xh / 2, self.bar
        radius = self.cap * 0.62
        dots, rays = [], []
        for i in range(8):
            a = math.radians(90 + 45 * i)
            px, py = cx + radius * math.cos(a), cy + radius * math.sin(a)
            dots.append(rect(px - t * 0.55, py - t * 0.55, px + t * 0.55, py + t * 0.55))
            rays += polyline(
                [
                    (cx + (radius - t) * math.cos(a), cy + (radius - t) * math.sin(a)),
                    (cx + (radius + t * 0.9) * math.cos(a), cy + (radius + t * 0.9) * math.sin(a)),
                ],
                t * 0.9,
            )
        return dots, rays

    def hundred_thousands_sign(self) -> Shape:  # ҈
        return self._circle_of_eight()[0]

    def millions_sign(self) -> Shape:  # ҉
        return self._circle_of_eight()[1]
