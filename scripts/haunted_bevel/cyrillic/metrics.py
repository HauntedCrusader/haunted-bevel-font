"""The measurements every Cyrillic letter is drawn with, taken from the
Latin letters of the same weight, so Cyrillic and Latin match."""

import math

from fontTools.ttLib import TTFont

from ..geometry import Contour, Shape, area, bbox, crossings_v, mirror_v, move
from ..glyphs import GlyphReader


def corner_cut(contour: Contour) -> float:
    """Size of the cut on the bottom-left corner of a contour."""
    b = bbox([contour])
    return min(x for x, y in contour if abs(y - b[1]) < 0.6) - b[0]


def at_zero(shape: Shape) -> Shape:
    """A copy of the shape moved so its ink starts at x = 0."""
    b = bbox(shape)
    return move([list(c) for c in shape], -b[0], 0)


class Metrics:
    """Measurements of one weight. Letters are drawn from x = 0 with these;
    capitals are `cap` high (small capitals are scaled down afterwards)."""

    def __init__(self, font: TTFont):
        self.read = read = GlyphReader(font)
        self.cap = read.cap_height
        self.xh = read.x_height
        self.stem = read.stem  # vertical stem (l)
        self.asc = read.ascender
        self.desc = read.descender
        self.width_n = read.ink_width("n")
        self._measure_strokes()
        self._measure_depths_and_scales()
        self._measure_sidebearings()
        self._measure_proportions()

    def _measure_strokes(self):
        """Bars, widths and corner cuts, from E, H, O, N and n."""
        C = self.contours
        E = C("E")
        bE = bbox(E)
        ys = crossings_v(E, (bE[0] + self.stem + bE[2]) / 2)
        self.bar = ys[1] - ys[0]  # horizontal bar (E)
        H = C("H")
        bH = bbox(H)
        self.width = bH[2] - bH[0]  # the standard letter width (H)
        ys = crossings_v(H, (bH[0] + bH[2]) / 2)
        self.crossbar = (ys[0], ys[1])  # bottom and top of H's crossbar
        self.crossbar_mid = (ys[0] + ys[1]) / 2

        o_cap = C("O")
        self.outer_cut = corner_cut(max(o_cap, key=lambda c: abs(area(c))))  # O's outer corners
        self.inner_cut = corner_cut(min(o_cap, key=lambda c: abs(area(c))))  # O's counter
        self.cut = max(3, round(self.bar * 0.12))  # small cut on stem and bar ends
        # outer cut where a stem turns into a bar (Ч, Ђ)
        self.turn_cut = min(self.outer_cut * 0.8, (self.stem + self.bar) * 0.6)
        self.diagonal = self._diagonal_thickness()
        self.notch = self._shoulder_notch()

    def _measure_depths_and_scales(self):
        """Ink widths, descender depths, and the small-capital scales."""
        read = self.read
        self.width_E = read.ink_width("E")
        self.width_O = read.ink_width("O")
        self.width_C = read.ink_width("C")
        self.tail_depth = round(-self.desc * 0.75)  # tails of Д Ц Щ Џ Ђ
        self.tail_depth_l = round(-self.desc * 0.8)  # the same, lowercase
        self.upturn = round(self.cap * 0.16)  # upturn of Ґ
        self.upturn_l = round(self.xh * 0.25)

        # small capitals: scaled to the x-height, then thickened back to the
        # same stem and bar
        self.small_y = (self.xh - self.bar) / (self.cap - self.bar)
        self.thicken_y = self.bar * (1 - self.small_y) / 2
        self.small_x = self.width_n / self.width
        self.thicken_x = self.stem * (1 - self.small_x) / 2

    def _measure_sidebearings(self):
        """Sidebearings of the capitals, from Latin letters with the same kind
        of side; the lowercase take them × `lower`."""
        read = self.read
        self.sb_stem = read.lsb("H")
        self.sb_round = read.lsb("O")
        self.sb_bowl = read.rsb("B")
        self.sb_diagonal = read.rsb("K")
        self.sb_bar = read.rsb("E")
        self.sb_open = read.rsb("C")
        self.sb_leg = read.rsb("R")
        self.sb_top = read.lsb("T")
        self.lower = read.lsb("n") / self.sb_stem

    def _measure_proportions(self):
        """Proportions of some letters, and Ь's bowl (P's, upside down)."""
        self.width_sha = self.width * 1.42  # Ш, Щ, Ѡ
        self.de_inset = self.width * 0.1  # Д: the house stands this far in from its feet
        self.width_de = self.width + 2 * self.de_inset
        self.el_inset = max(self.stem * 1.2, self.cap * 0.13)  # Л: room for the kicked-out leg

        P = self.contours("P")
        bP = bbox(P)
        self.soft = move(mirror_v(P, self.cap / 2), -bP[0], 0)
        self.width_soft = bP[2] - bP[0]
        self.bowl_top = max(
            y for y in crossings_v(self.soft, self.width_soft * 0.6) if y < self.cap * 0.8
        )

    def contours(self, ch: str) -> Shape:
        return [list(c) for c in self.read.contours(ch)]

    def _diagonal_thickness(self) -> float:
        """Thickness of N's diagonal, measured across it."""
        N = self.contours("N")
        bN = bbox(N)
        cap, stem = self.cap, self.stem
        drop = cap - min(y for y in crossings_v(N, bN[0] + stem + 1) if y > cap / 3)
        run = bN[2] - bN[0] - 2 * stem
        return drop * run / math.hypot(run, cap - drop)

    def _shoulder_notch(self) -> float:
        """Depth of the 45° notch where the shoulder of n leaves the stem."""
        n = self.contours("n")
        bn = bbox(n)
        outline = max(n, key=lambda c: abs(area(c)))
        xh = self.xh
        return max(
            xh - p[1]
            for p, q in zip(outline, outline[1:] + outline[:1], strict=True)
            if abs(q[1] - xh) < 1 and p[1] < xh - 20 and q[0] > p[0] > bn[0] + self.stem - 6
        )
