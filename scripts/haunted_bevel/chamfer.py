"""Turn Rajdhani's rounded corners into straight 45° cuts.

Two passes:

1. chamfer_outlines() replaces every quadratic curve: a curve that turns a
   corner becomes a straight cut, `k` of the way back from the corner
   (Haunted Bevel uses k = 0.5); a long gentle curve becomes straight chords.
2. square_chamfers() runs at the end of the build and makes every short
   slanted cut exactly 45°; where a 45° cut does not fit, the corner is left
   sharp.
"""

import math

import pathops
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.basePen import AbstractPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

from .geometry import Point, line_intersection

SHORT_LEG = 40  # curves with legs shorter than this (units) are cut at most halfway
CORNER_ANGLES = (30, 150)  # a curve that turns between these (degrees) is a corner
CUT_MAX = 70  # a slanted edge up to this long (units) can be a corner cut
REACH_MAX = 60  # a cut is never moved more than this from where it was


def _unit(v: Point) -> Point:
    length = math.hypot(*v)
    return (v[0] / length, v[1] / length) if length else (0, 0)


def _angle(a: Point, b: Point) -> float:
    """Angle in degrees between two unit vectors."""
    return math.degrees(math.acos(max(-1, min(1, a[0] * b[0] + a[1] * b[1]))))


def _on_axis(v: Point, tol: float = 0.035) -> bool:
    """True if the vector is (nearly) horizontal or vertical."""
    return abs(v[0]) < tol * math.hypot(*v) or abs(v[1]) < tol * math.hypot(*v)


def _cross(a: Point, b: Point) -> float:
    return a[0] * b[1] - a[1] * b[0]


def _round(p: Point) -> tuple[int, int]:
    return (round(p[0]), round(p[1]))


class ChamferPen(AbstractPen):
    """A pen that draws into `out` with every quadratic curve replaced by
    straight lines (see the module docstring)."""

    def __init__(self, out, k: float, short_leg: float = SHORT_LEG):
        self.out = out
        self.k = k
        self.short_leg = short_leg
        self.cur = None

    # ---- pen protocol ----

    def moveTo(self, p):
        self.cur = p
        self.out.moveTo(_round(p))

    def lineTo(self, p):
        self.cur = p
        self.out.lineTo(_round(p))

    def qCurveTo(self, *pts):
        if pts[-1] is None:
            self._all_curve_contour(pts[:-1])
            return
        s, e = self.cur, pts[-1]
        d0 = _unit((pts[0][0] - s[0], pts[0][1] - s[1]))
        d1 = _unit((e[0] - pts[-2][0], e[1] - pts[-2][1]))
        turn = _angle(d0, d1)
        corner = line_intersection(s, d0, e, d1)
        if corner and CORNER_ANGLES[0] <= turn <= CORNER_ANGLES[1] and corner[1] > 0:
            self._corner(s, corner[0], e)
        elif turn < 10 and _on_axis(d0) and _on_axis(d1) and self._jog(s, d0, e):
            pass  # S-shaped step between two parallel straight edges: a 45° jog
        else:
            self._pieces(s, list(pts[:-1]), e)
        self.cur = e

    def closePath(self):
        self.out.closePath()

    def endPath(self):
        self.out.endPath()

    def addComponent(self, glyph_name, transformation):
        self.out.addComponent(glyph_name, transformation)

    # ---- curves ----

    def _all_curve_contour(self, off_curve):
        """A contour with no on-curve points (round dots): an octagon-like
        polygon through the midpoints of the curve pieces."""
        n = len(off_curve)
        poly = []
        for i in range(n):
            a, b, c = off_curve[i - 1], off_curve[i], off_curve[(i + 1) % n]
            p0 = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            p2 = ((b[0] + c[0]) / 2, (b[1] + c[1]) / 2)
            poly.append(p0)
            poly.append(
                (
                    0.25 * p0[0] + 0.5 * b[0] + 0.25 * p2[0],
                    0.25 * p0[1] + 0.5 * b[1] + 0.25 * p2[1],
                )
            )
        self.out.moveTo(_round(poly[0]))
        for p in poly[1:]:
            self.out.lineTo(_round(p))
        self.cur = None

    def _pieces(self, s, off_curve, e):
        """A long, gentle or S-shaped curve: each quadratic piece that turns
        like a corner gets a cut, the others become straight chords (never
        outside the curve, so no loops)."""
        p0 = s
        for i, q in enumerate(off_curve):
            if i == len(off_curve) - 1:
                p2 = e
            else:
                p2 = ((q[0] + off_curve[i + 1][0]) / 2, (q[1] + off_curve[i + 1][1]) / 2)
            a0 = _unit((q[0] - p0[0], q[1] - p0[1]))
            a1 = _unit((p2[0] - q[0], p2[1] - q[1]))
            if CORNER_ANGLES[0] <= _angle(a0, a1) <= CORNER_ANGLES[1]:
                self._corner(p0, q, p2)
            else:
                self.out.lineTo(_round(p2))
            p0 = p2

    def _jog(self, s, d, e):
        """Replace an S-shaped curve between two parallel axis-aligned edges by
        one 45° segment centred on the curve. False if it does not fit (the
        step is steeper than 45°)."""
        dx, dy = e[0] - s[0], e[1] - s[1]
        horizontal_edges = abs(d[0]) > abs(d[1])
        run, rise = (dx, dy) if horizontal_edges else (dy, dx)
        if abs(run) < abs(rise) or rise == 0:
            return False
        sign = 1 if run > 0 else -1
        mid = (s[0] + e[0]) / 2 if horizontal_edges else (s[1] + e[1]) / 2
        h = abs(rise) / 2
        if horizontal_edges:
            a, b = (mid - sign * h, s[1]), (mid + sign * h, e[1])
        else:
            a, b = (s[0], mid - sign * h), (e[0], mid + sign * h)
        for q in (a, b, e):
            self.out.lineTo(_round(q))
        return True

    def _corner(self, s, c, e):
        """Cut the corner c between s and e. A right-angle corner is cut k of
        the way back from c (square_chamfers() makes it exactly 45°). A corner
        between a straight (horizontal/vertical) side and a slanted one becomes
        a single 45° cut that meets the straight side."""
        d0 = (c[0] - s[0], c[1] - s[1])
        d1 = (e[0] - c[0], e[1] - c[1])
        if _on_axis(d1) and not _on_axis(d0) and self._cut45(s, d0, c, e, d1, False):
            return
        if (
            _on_axis(d0)
            and not _on_axis(d1)
            and self._cut45(e, (-d1[0], -d1[1]), c, s, (-d0[0], -d0[1]), True)
        ):
            return
        leg = max(math.dist(s, c), math.dist(e, c))
        k = self.k if leg >= self.short_leg else min(self.k, 0.5)
        a = (c[0] + k * (s[0] - c[0]), c[1] + k * (s[1] - c[1]))
        b = (c[0] + k * (e[0] - c[0]), c[1] + k * (e[1] - c[1]))
        if k < 1:
            self.out.lineTo(_round(a))
        self.out.lineTo(_round(b))
        if k < 1 and _round(b) != _round(e):
            self.out.lineTo(_round(e))

    def _cut45(self, s, d0, c, e, d1, backwards):
        """From s, leave at the 45° direction closest to d0 and meet the
        straight side through e (direction d1) between c and e."""
        best = None
        for w in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            dot = w[0] * d0[0] + w[1] * d0[1]
            if dot > 0 and (best is None or dot > best[0]):
                best = (dot, w)
        if not best:
            return False
        w = best[1]
        den = w[0] * d1[1] - w[1] * d1[0]
        if abs(den) < 1e-9:
            return False
        t = ((e[0] - s[0]) * d1[1] - (e[1] - s[1]) * d1[0]) / den
        P = (s[0] + t * w[0], s[1] + t * w[1])
        ce = math.dist(c, e)
        # P has to land on the straight side, between (about) c and e
        along = ((P[0] - c[0]) * (e[0] - c[0]) + (P[1] - c[1]) * (e[1] - c[1])) / (ce or 1)
        if t <= 0 or along < -0.15 * ce or along > 0.95 * ce:
            return False
        self.out.lineTo(_round(P))
        # backwards: the drawing goes e → P → s in the original direction
        self.out.lineTo(_round(s if backwards else e))
        return True


def _sync_side_bearing(font: TTFont, name: str):
    """Make the left side bearing the outline's xMin again. A chamfered
    corner reaches a little past the curve it replaces, so xMin moves; if
    the side bearing stayed, every program that draws the glyph would move
    it by the difference (and Ì would no longer line up with I)."""
    glyph = font["glyf"][name]
    if hasattr(glyph, "xMin"):
        advance, _ = font["hmtx"][name]
        font["hmtx"][name] = (advance, glyph.xMin)


def chamfer_outlines(font: TTFont, k: float):
    """Replace the curves of every simple glyph (see ChamferPen)."""
    glyph_set, glyf = font.getGlyphSet(), font["glyf"]
    new = {}
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.isComposite() or g.numberOfContours == 0:
            continue
        pen = TTGlyphPen(glyph_set)
        glyph_set[name].draw(ChamferPen(pen, k))
        new[name] = pen.glyph()
    for name, g in new.items():
        glyf[name] = g
    for name in font.getGlyphOrder():
        glyf[name].recalcBounds(glyf)
        _sync_side_bearing(font, name)


# ---------- every cut at 45° ----------


def _merge_collinear(pts):
    """Drop points that lie on a straight edge (the chamfer leaves them)."""
    k = 0
    while len(pts) > 3 and k < len(pts):
        a, b, c = pts[k - 1], pts[k], pts[(k + 1) % len(pts)]
        u, v = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        lu, lv = math.hypot(*u), math.hypot(*v)
        if b == a or (
            lu
            and lv
            and u[0] * v[0] + u[1] * v[1] > 0
            and abs(_cross(u, v)) / (lu * lv) < math.sin(math.radians(5))
        ):
            pts = pts[:k] + pts[k + 1 :]
        else:
            k += 1
    return pts


def _is_cut_candidate(e, length, stem):
    """A short slanted edge that is not already at 45°."""
    return not (
        length == 0
        or length > min(1.25 * stem, CUT_MAX)
        or _on_axis(e)
        or abs(abs(e[0]) - abs(e[1])) <= 0.035 * length
    )


def _is_cut_corner(c, p0, p1, p2, p3) -> bool:
    """False when the "corner" c of the cut p1→p2 lies beyond the far end of
    a neighbouring edge that is shorter than the cut itself: that sliver and
    the diagonal next to it only meet if extended past their ends, and there
    is no corner to cut there (Ѵ in the Mono, where narrowing the letter
    leaves a 2-unit edge beside the cut at the top of the arm)."""
    cut = math.dist(p1, p2)

    def beyond(start, end):  # c is past `end`, on a short edge from `start`
        d = (end[0] - start[0], end[1] - start[1])
        short = math.hypot(*d) < cut
        return short and (c[0] - end[0]) * d[0] + (c[1] - end[1]) * d[1] > 0

    return not (beyond(p1, p0) or beyond(p2, p3))


def _best_45_cut(u, v, size, room1, room2):
    """Lengths (along u and along v from the corner) of the 45° cut closest
    in size to the old one, or None if no 45° cut fits."""
    best = None
    for d in ((1, 1), (1, -1)):
        cu, cv = _cross(u, d), _cross(v, d)
        for s_, t_ in (
            (size, size * cu / cv if cv else None),
            (size * cv / cu if cu else None, size),
        ):
            if s_ is None or t_ is None or s_ <= 0.5 or t_ <= 0.5:
                continue
            if s_ > room1 or t_ > room2 or max(s_, t_) > 2.5 * size:
                continue
            score = abs(s_ - t_)
            if best is None or score < best[0]:
                best = (score, s_, t_)
    return best


def _square(pts, stem):
    """One pass over a closed contour (straight lines only). Every short
    slanted edge between two longer edges is a corner cut: it is redrawn at
    exactly 45°, keeping its size; where a 45° cut does not fit the corner,
    the corner is left sharp. Returns (new points, changed?)."""
    pts = _merge_collinear(pts)
    n = len(pts)
    out, i, changed = [], 0, False
    skip = set()
    while i < n:
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        e = (p2[0] - p1[0], p2[1] - p1[1])
        if i in skip or not _is_cut_candidate(e, math.hypot(*e), stem):
            if i not in skip:
                out.append(p1)
            i += 1
            continue
        a = (p1[0] - p0[0], p1[1] - p0[1])  # incoming edge
        b = (p3[0] - p2[0], p3[1] - p2[1])  # outgoing edge
        if max(math.hypot(*a), math.hypot(*b)) < math.hypot(*e) or not (_on_axis(a) or _on_axis(b)):
            # not a cut between two strokes (a notch, or part of a curve
            # between diagonals): leave it as it is
            out.append(p1)
            i += 1
            continue
        den = _cross(a, b)
        if abs(den) < 1e-9 * (math.hypot(*a) * math.hypot(*b) or 1):
            out.append(p1)  # parallel neighbours: not a corner
            i += 1
            continue
        t = _cross((p2[0] - p0[0], p2[1] - p0[1]), b) / den
        c = (p0[0] + t * a[0], p0[1] + t * a[1])  # the corner the cut replaced
        if not _is_cut_corner(c, p0, p1, p2, p3):
            out.append(p1)
            i += 1
            continue
        l1, l2 = math.dist(c, p1), math.dist(c, p2)
        room1, room2 = math.dist(c, p0) - 1, math.dist(c, p3) - 1
        if max(l1, l2) > min(stem, REACH_MAX) or room1 <= 0 or room2 <= 0:
            out.append(p1)
            i += 1
            continue
        u = ((p0[0] - c[0]) / math.dist(c, p0), (p0[1] - c[1]) / math.dist(c, p0))
        v = ((p3[0] - c[0]) / math.dist(c, p3), (p3[1] - c[1]) / math.dist(c, p3))
        best = _best_45_cut(u, v, min(l1, l2), room1, room2)
        if best:
            _, s_, t_ = best
            A = (round(c[0] + s_ * u[0]), round(c[1] + s_ * u[1]))
            B = (round(c[0] + t_ * v[0]), round(c[1] + t_ * v[1]))
            out += [A, B]
        else:
            out.append((round(c[0]), round(c[1])))  # the cut is "covered": sharp corner
        changed = True
        skip.add((i + 1) % n)
        if (i + 1) % n == 0 and out:
            out.pop(0)
        i += 1
    clean = [q for k, q in enumerate(out) if q != out[k - 1]] if len(out) > 1 else out
    return clean, changed


def _crosses_itself(glyph, glyf) -> bool:
    """True if the outline crosses itself (its area changes when simplified)."""
    before = AreaPen()
    glyph.draw(before, glyf)
    path = pathops.Path()
    glyph.draw(path.getPen(), glyf)
    after = AreaPen()
    pathops.simplify(path, clockwise=True).draw(after)
    return abs(abs(before.value) - abs(after.value)) > 3


def square_chamfers(font: TTFont, stem: float):
    """Make every corner cut 45° in all simple glyphs (straight lines only)."""
    glyf = font["glyf"]
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.isComposite() or g.numberOfContours <= 0:
            continue
        coords, ends, flags = g.getCoordinates(glyf)
        if any(not (flag & 1) for flag in flags):
            continue  # still has curves
        start, contours, any_change = 0, [], False
        for end in ends:
            pts = [tuple(coords[k]) for k in range(start, end + 1)]
            start = end + 1
            for _ in range(4):
                pts, changed = _square(pts, stem)
                any_change |= changed
                if not changed:
                    break
            if len(pts) >= 3:
                contours.append(pts)
        if not any_change:
            continue
        pen = TTGlyphPen(None)
        for c in contours:
            pen.moveTo(c[0])
            for q in c[1:]:
                pen.lineTo(q)
            pen.closePath()
        new = pen.glyph()
        new.recalcBounds(glyf)
        if _crosses_itself(new, glyf) and not _crosses_itself(g, glyf):
            continue  # the new outline would cross itself: keep the old one
        glyf[name] = new
        _sync_side_bearing(font, name)
