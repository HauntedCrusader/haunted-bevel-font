"""Parts that many Cyrillic letters share: tails and hooks under the
baseline, shoulders, accents, and the small-capital transformation that turns
a capital into a lowercase letter."""

import math

from fontTools.ttLib import TTFont

from ..geometry import (
    Shape,
    bbox,
    counter,
    crossings_h,
    crossings_v,
    embolden_xy,
    make_clockwise,
    mirror_h,
    move,
    polyline,
    rect,
    scale_xy,
    snap45,
    union,
)
from ..glyphs import extra_contours
from .metrics import Metrics

# accents taken from Latin letters: name -> (accented letter, plain letter)
LATIN_ACCENTS = {
    "grave": ("È", "E"),
    "acute": ("Á", "A"),
    "dier": ("Ë", "E"),
    "breve": ("Ă", "A"),
    "grave_l": ("è", "e"),
    "acute_l": ("á", "a"),
    "dier_l": ("ë", "e"),
    "breve_l": ("ă", "a"),
    "macron": ("Ā", "A"),
    "dacute": ("Ő", "O"),
    "caron": ("Č", "C"),
    "macron_l": ("ā", "a"),
    "dacute_l": ("ő", "o"),
    "caron_l": ("č", "c"),
}


def clean_crossings(shape: Shape, bar: float) -> list[float]:
    """x positions where the outline is crossed only by horizontal bars (the
    glyph can be widened there without bending anything): the middle of each
    such stretch between 15% and 85% of the width."""
    b = bbox(shape)
    w = b[2] - b[0]

    def is_clean(x):
        for c in shape:
            for i in range(len(c)):
                (x0, y0), (x1, y1) = c[i], c[(i + 1) % len(c)]
                if abs(x0 - x) < 12 or ((x0 - x) * (x1 - x) < 0 and abs(y1 - y0) > 1e-6):
                    return False
        ys = crossings_v(shape, x)
        return bool(ys) and all(ys[i + 1] - ys[i] <= bar for i in range(0, len(ys) - 1, 2))

    xs = [b[0] + w * (0.15 + 0.7 * i / 140) for i in range(141)]
    groups, cur = [], []
    for x in xs:
        if is_clean(x):
            cur.append(x)
        elif cur:
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    return [g[len(g) // 2] for g in groups]


class Parts(Metrics):
    def __init__(self, font: TTFont):
        super().__init__(font)
        self.accents = self._accents()

    # ---- accents ----

    def _accents(self) -> dict[str, Shape]:
        """Accents centred on x = 0 (height kept): the Latin ones, the double
        grave and the titlo (a bar with its ends turned down)."""
        C, cut = self.contours, self.cut
        accents = {}
        for name, (accented, plain) in LATIN_ACCENTS.items():
            accent = extra_contours(C(accented), C(plain))
            b = bbox(accent)
            accents[name] = move(accent, -(b[0] + b[2]) / 2, 0)
        for case in ("", "_l"):
            grave = accents["grave" + case]
            gb = bbox(grave)
            gw = gb[2] - gb[0]
            accents["dgrave" + case] = move(grave, -gw * 0.62, 0) + move(grave, gw * 0.62, 0)
            y = bbox(accents["acute" + case])[1]
            w, t = self.width * 0.5, self.bar * 0.8
            accents["titlo" + case] = [
                rect(-w / 2, y + t, w / 2, y + 2 * t, tl=cut, tr=cut),
                rect(-w / 2, y, -w / 2 + t, y + 2 * t, bl=cut),
                rect(w / 2 - t, y, w / 2, y + 2 * t, br=cut),
            ]
        return accents

    def with_accent(self, shape: Shape, accent: str, cx=None) -> Shape:
        """The shape with an accent centred over it (or over cx)."""
        b = bbox(shape)
        cx = (b[0] + b[2]) / 2 if cx is None else cx
        return shape + move(self.accents[accent], cx, 0)

    # ---- small capitals ----

    def small_cap(self, shape: Shape) -> Shape:
        """A capital turned into a lowercase letter: scaled to the x-height and
        thickened back, so stems and bars keep their weight.

        Where the letter has a stretch crossed only by bars, it is scaled the
        same both ways (angles kept) and widened there; otherwise (diagonals
        across the middle) x and y are scaled apart and the cuts are squared
        to 45° again.
        """
        sx, sy, ay = self.small_x, self.small_y, self.thicken_y
        xs = clean_crossings(shape, self.bar * 1.6)
        if not xs:
            shape = embolden_xy(scale_xy(shape, sx, sy), self.thicken_x, ay)
            return snap45(move(shape, 0, ay), math.degrees(math.atan2(sy, sx)))
        b = bbox(shape)
        dx = (b[2] - b[0] - self.stem) * (sx - sy)

        def widen(px):
            return px + dx * sum(px > x * sy for x in xs) / len(xs)

        shape = [[(widen(px), py) for px, py in c] for c in scale_xy(shape, sy, sy)]
        shape = embolden_xy(shape, self.stem * (1 - sy) / 2, ay)
        return move(shape, 0, ay)

    # ---- stems on a base, shoulders, frames ----

    def cup(self, w, h, stems) -> Shape:
        """Ш-like: stems standing on a base bar."""
        stem, cut = self.stem, self.cut
        shape = [rect(0, 0, w, self.bar, bl=cut, br=cut)]
        for x in stems:
            shape.append(rect(x, 0, x + stem, h, tl=cut, tr=cut))
        return shape

    def arch(self, x, x_end, y_top) -> Shape:
        """An h-shaped shoulder from a stem at x out to x_end (Ћ, Ђ, Һ…): the
        bar's top at y_top, the right stem down to the baseline."""
        v, t, cut, R, r, k = (
            self.stem,
            self.bar,
            self.cut,
            self.outer_cut,
            self.inner_cut,
            self.notch,
        )
        return [
            make_clockwise(
                [
                    (x + v / 2, y_top - k),
                    (x + v, y_top - k),
                    (x + v + k, y_top),
                    (x_end - R, y_top),
                    (x_end, y_top - R),
                    (x_end, cut),
                    (x_end - cut, 0),
                    (x_end - v + cut, 0),
                    (x_end - v, cut),
                    (x_end - v, y_top - t - r),
                    (x_end - v - r, y_top - t),
                    (x + v + k, y_top - t),
                    (x + v, y_top - t - k),
                    (x + v / 2, y_top - t - k),
                ]
            )
        ]

    def frame(self, x0, y0, x1, y1) -> Shape:
        """A box with O's corner cuts and its counter (Ю, Ф)."""
        R, r = self.outer_cut, self.inner_cut
        return [
            rect(x0, y0, x1, y1, R, R, R, R),
            counter(x0 + self.stem, y0 + self.bar, x1 - self.stem, y1 - self.bar, r, r, r, r),
        ]

    def te(self, cx, y0, y1, w) -> Shape:
        """A small т standing on y0, w wide."""
        t, cut, v = self.bar, self.cut, self.stem
        return [
            rect(cx - w / 2, y1 - t, cx + w / 2, y1, bl=cut, br=cut, tl=cut, tr=cut),
            rect(cx - v / 2, y0, cx + v / 2, y1, bl=cut, br=cut),
        ]

    def iotified(self, shape: Shape, y_bar, height=None) -> Shape:
        """Iotified letters: І joined by a bar to the letter (і: height xh)."""
        v, t, cut = self.stem, self.bar, self.cut
        height = self.cap if height is None else height
        b = bbox(shape)
        x_letter = v + (self.width if height == self.cap else self.width_n) * 0.2
        shape = move([list(c) for c in shape], x_letter - b[0], 0)
        x_join = min(crossings_h(shape, y_bar)) + v * 0.5
        return [
            rect(0, 0, v, height, bl=cut, br=cut, tl=cut, tr=cut),
            rect(v / 2, y_bar - t / 2, x_join, y_bar + t / 2),
            *shape,
        ]

    def tick(self, shape: Shape, y_bowl, corner) -> Shape:
        """Ҏ ҏ: a short 45° stroke across the bowl's lower right corner cut."""
        w = bbox(shape)[2]
        mx, my = w - corner / 2, y_bowl + corner / 2  # the middle of the cut
        inside, outside = (self.stem + self.inner_cut) * 0.75, self.stem * 0.75
        k = 1 / math.sqrt(2)
        return shape + polyline(
            [(mx - inside * k, my + inside * k), (mx + outside * k, my - outside * k)],
            self.stem * 0.7,
        )

    # ---- below the baseline ----

    def tail(self, x_right, depth, pointed=False) -> Shape:
        """Ц-style tail to the right of a stem that ends at x_right
        (pointed: the "with tail" letters)."""
        v, t, cut = self.stem, self.bar, self.cut
        return [
            rect(x_right - v, 0, x_right + v, t, bl=cut, br=cut),
            rect(
                x_right,
                -depth,
                x_right + v,
                t,
                bl=(v if pointed else cut),
                br=(0 if pointed else cut),
            ),
        ]

    def tail_left(self, x_left, depth) -> Shape:
        """A tail to the left of a stem that starts at x_left (Ӌ)."""
        v, t, cut = self.stem, self.bar, self.cut
        return [
            rect(x_left - v, 0, x_left + v, t, bl=cut, br=cut),
            rect(x_left - v, -depth, x_left, t, bl=cut, br=cut),
        ]

    def hook(self, x_right, depth, base=20, stem=None, reach=None) -> Shape:
        """A leg going down below the baseline and hooking left (Ђ, Ӈ…), its
        foot reaching `reach` past the leg (default: 0.3 of the width)."""
        lw = self.stem if stem is None else stem
        t, cut, r, turn = self.bar, self.cut, self.inner_cut, self.turn_cut
        fw = lw + (self.width * 0.3 if reach is None else reach)
        y = -depth
        xr = x_right
        return [
            make_clockwise(
                [
                    (xr - lw, base),
                    (xr, base),
                    (xr, y + turn),
                    (xr - turn, y),
                    (xr - fw + cut, y),
                    (xr - fw, y + cut),
                    (xr - fw, y + t - cut),
                    (xr - fw + cut, y + t),
                    (xr - lw - r, y + t),
                    (xr - lw, y + t + r),
                ]
            )
        ]

    def hook_right(self, x_left, depth) -> Shape:
        """A hook to the right under a stem that starts at x_left."""
        return mirror_h(self.hook(x_left + self.stem, depth), x_left + self.stem / 2)

    @staticmethod
    def foot(shape: Shape) -> tuple[float, float]:
        """The flat bottom of the right foot: (x_left, x_right)."""
        feet = [
            (min(p[0], q[0]), max(p[0], q[0]))
            for c in union(shape)
            for p, q in zip(c, c[1:] + c[:1], strict=True)
            if abs(p[1]) < 0.6 and abs(q[1]) < 0.6
        ]
        return max(feet, key=lambda e: e[1])

    def under_foot(self, shape: Shape, depth) -> Shape:
        """A descender under the flat bottom of the right foot (Қ Җ Ҳ)."""
        xa, xb = self.foot(shape)
        return [rect(xa, -depth, xb, 0.5, bl=self.cut, br=self.cut)]

    def hook_foot(self, shape: Shape, depth) -> Shape:
        """A hook under the right foot (Ӽ)."""
        xa, xb = self.foot(shape)
        return self.hook(xb, depth, base=0.5, stem=xb - xa)

    def under_mid(self, shape: Shape, depth) -> Shape:
        """A descender under the middle of the bottom bar (Ҙ Ҫ Ҿ)."""
        b = bbox(shape)
        cx = (b[0] + b[2]) / 2
        v = self.stem
        return [rect(cx - v / 2, -depth, cx + v / 2, self.bar * 0.6, bl=self.cut, br=self.cut)]

    def hook_up(self, x_stem_end, height=None, length=None) -> Shape:
        """A foot to the right of a stem ending at x_stem_end, turning up
        (the Komi letters)."""
        v, t, cut, r = self.stem, self.bar, self.cut, self.inner_cut
        length = max(self.width * 0.36, v * 2.3) if length is None else length
        height = self.cap * 0.32 if height is None else height
        k = min(self.turn_cut, t * 0.9, v * 0.9)
        xs = x_stem_end
        xe = xs + length
        return [
            rect(xs - v, 0, xe, t, bl=cut, br=k),
            rect(xe - v, 0, xe, height, br=k, tl=cut, tr=cut),
            make_clockwise([(xe - v, t), (xe - v - r, t), (xe - v, t + r)]),
        ]

    def de_feet(self, x0, x1, depth, foot=None) -> Shape:
        """Д's base: a bar with a foot (a stem wide) under each end."""
        t, cut = self.bar, self.cut
        foot = self.stem if foot is None else foot
        return [
            rect(x0, 0, x1, t, bl=cut, br=cut),
            rect(x0, -depth, x0 + foot, t, bl=cut, br=cut),
            rect(x1 - foot, -depth, x1, t, bl=cut, br=cut),
        ]
