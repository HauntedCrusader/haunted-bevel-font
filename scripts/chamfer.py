"""Chamfer Rajdhani: every rounded corner (a quadratic curve between two
straight segments) becomes a straight cut. k = size of the cut relative to
the original radius (1 = the whole curve becomes the cut; 0 = sharp corner).
Haunted Tempera uses k = 0.5."""
import math
from fontTools.pens.ttGlyphPen import TTGlyphPen

def inter(p, d, q, e):
    den = d[0]*e[1] - d[1]*e[0]
    if abs(den) < 1e-9: return None
    t = ((q[0]-p[0])*e[1] - (q[1]-p[1])*e[0]) / den
    return (p[0]+t*d[0], p[1]+t*d[1]), t

def norm(v):
    l = math.hypot(*v); return (v[0]/l, v[1]/l) if l else (0, 0)

class ChamferPen:
    def __init__(self, out, k, pequena=40):
        # curves with legs shorter than `pequena` units (tilde, cedilla, small
        # details) are cut at most halfway
        self.out, self.k, self.pequena = out, k, pequena
    def moveTo(self, p): self.cur = self.start = p; self.out.moveTo(self._r(p))
    def lineTo(self, p): self.cur = p; self.out.lineTo(self._r(p))
    def _r(self, p): return (round(p[0]), round(p[1]))
    def qCurveTo(self, *pts):
        if pts[-1] is None:  # all-curve contour (round dots): polygon
            offs = pts[:-1]; n = len(offs); poly = []
            for i in range(n):
                a = offs[i-1]; b = offs[i]; c = offs[(i+1) % n]
                p0 = ((a[0]+b[0])/2, (a[1]+b[1])/2); p2 = ((b[0]+c[0])/2, (b[1]+c[1])/2)
                poly.append(p0)
                poly.append((0.25*p0[0]+0.5*b[0]+0.25*p2[0], 0.25*p0[1]+0.5*b[1]+0.25*p2[1]))
            self.out.moveTo(self._r(poly[0]))
            for p in poly[1:]: self.out.lineTo(self._r(p))
            self.cur = None
            return
        s, e = self.cur, pts[-1]
        d0 = norm((pts[0][0]-s[0], pts[0][1]-s[1]))
        d1 = norm((e[0]-pts[-2][0], e[1]-pts[-2][1]))
        ang = math.degrees(math.acos(max(-1, min(1, d0[0]*d1[0]+d0[1]*d1[1]))))
        r = inter(s, d0, e, d1)
        if r and 30 <= ang <= 150 and r[1] > 0:
            self._corner(s, r[0], e)
        elif ang < 10 and _axis(d0) and _axis(d1) and self._jog(s, d0, e):
            pass  # S-shaped step between two parallel straight edges: a 45° jog
        else:
            # long, gentle or S-shaped curve: look at each quadratic piece;
            # a piece that turns like a corner gets a cut, the others become
            # straight chords (never outside the curve, so no loops)
            offs = list(pts[:-1])
            p0 = s
            for i, q in enumerate(offs):
                p2 = e if i == len(offs) - 1 else ((q[0]+offs[i+1][0])/2, (q[1]+offs[i+1][1])/2)
                a0 = norm((q[0]-p0[0], q[1]-p0[1])); a1 = norm((p2[0]-q[0], p2[1]-q[1]))
                t = math.degrees(math.acos(max(-1, min(1, a0[0]*a1[0]+a0[1]*a1[1]))))
                if 30 <= t <= 150:
                    self._corner(p0, q, p2)
                else:
                    self.out.lineTo(self._r(p2))
                p0 = p2
        self.cur = e
    def _jog(self, s, d, e):
        """Replace an S-shaped curve between two parallel axis-aligned
        edges by one 45° segment centred on the curve. False if it does
        not fit (the step is steeper than 45°)."""
        dx, dy = e[0] - s[0], e[1] - s[1]
        if abs(d[0]) > abs(d[1]):          # horizontal edges: the step is vertical
            run, rise = dx, dy
        else:                              # vertical edges: the step is horizontal
            run, rise = dy, dx
        if abs(run) < abs(rise) or rise == 0:
            return False
        sr = 1 if run > 0 else -1
        m = (s[0] + e[0]) / 2 if abs(d[0]) > abs(d[1]) else (s[1] + e[1]) / 2
        h = abs(rise) / 2
        if abs(d[0]) > abs(d[1]):
            a, b = (m - sr * h, s[1]), (m + sr * h, e[1])
        else:
            a, b = (s[0], m - sr * h), (e[0], m + sr * h)
        for q in (a, b, e):
            self.out.lineTo(self._r(q))
        return True

    def _corner(self, s, c, e):
        """Cut the corner c between s and e. A right-angle corner is cut k
        of the way back from c (square_chamfers makes it exactly 45°). A
        corner between a straight (horizontal/vertical) side and a slanted
        one becomes a single 45° cut that meets the straight side."""
        d0 = (c[0] - s[0], c[1] - s[1]); d1 = (e[0] - c[0], e[1] - c[1])
        if _axis(d1) and not _axis(d0) and self._cut45(s, d0, c, e, d1, False):
            return
        if _axis(d0) and not _axis(d1) and self._cut45(e, (-d1[0], -d1[1]), c, s, (-d0[0], -d0[1]), True):
            return
        perna = max(math.dist(s, c), math.dist(e, c))
        k = self.k if perna >= self.pequena else min(self.k, 0.5)
        a = (c[0]+k*(s[0]-c[0]), c[1]+k*(s[1]-c[1]))
        b = (c[0]+k*(e[0]-c[0]), c[1]+k*(e[1]-c[1]))
        if k < 1:
            self.out.lineTo(self._r(a))
        self.out.lineTo(self._r(b))
        if k < 1 and self._r(b) != self._r(e):
            self.out.lineTo(self._r(e))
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
        lam = ((P[0] - c[0]) * (e[0] - c[0]) + (P[1] - c[1]) * (e[1] - c[1])) / (ce or 1)
        if t <= 0 or lam < -0.15 * ce or lam > 0.95 * ce:
            return False
        if backwards:   # drawing goes e→P→s in the original direction
            self.out.lineTo(self._r(P)); self.out.lineTo(self._r(s))
        else:
            self.out.lineTo(self._r(P)); self.out.lineTo(self._r(e))
        return True

    def closePath(self): self.out.closePath()
    def endPath(self): self.out.endPath()
    def addComponent(self, g, t): self.out.addComponent(g, t)

def set_names(f, familia, estilo):
    """Names for Windows/macOS: Regular and Bold form the basic style-linked
    pair; the other weights get their own family in name ID 1
    ("Haunted Tempera Medium") and the typographic family in IDs 16/17."""
    n = f['name']
    ribbi = estilo in ("Regular", "Bold")
    ps = f"{familia.replace(' ', '')}-{estilo.replace(' ', '')}"
    for nid in (1, 2, 4, 6, 16, 17):
        n.removeNames(nameID=nid)
    def put(nid, txt):
        n.setName(txt, nid, 3, 1, 0x409)
    put(1, familia if ribbi else f"{familia} {estilo}")
    put(2, estilo if ribbi else "Regular")
    put(4, f"{familia} {estilo}")
    put(6, ps)
    if not ribbi:
        put(16, familia); put(17, estilo)

def strip_hinting(f):
    """The outlines change, so the original TrueType hinting is removed."""
    for t in ('fpgm', 'prep', 'cvt ', 'hdmx', 'LTSH', 'VDMX'):
        if t in f: del f[t]
    for g in f['glyf'].glyphs.values():
        if hasattr(g, 'program'):
            from fontTools.ttLib.tables import ttProgram
            g.program = ttProgram.Program(); g.program.fromBytecode(b'')

def chamfer(f, k):
    gs = f.getGlyphSet(); glyf = f['glyf']
    novos = {}
    for nome in f.getGlyphOrder():
        g = glyf[nome]
        if g.isComposite() or g.numberOfContours == 0: continue
        pen = TTGlyphPen(gs)
        gs[nome].draw(ChamferPen(pen, k))
        novos[nome] = pen.glyph()
    for nome, g in novos.items():
        glyf[nome] = g
    for nome in f.getGlyphOrder():
        glyf[nome].recalcBounds(glyf)


# ---------- every cut at 45° ----------

def _axis(v, tol=0.035):
    return abs(v[0]) < tol * math.hypot(*v) or abs(v[1]) < tol * math.hypot(*v)


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


CUT_MAX = 70     # a slanted edge up to this long (units) can be a corner cut
REACH_MAX = 60   # a cut is never moved more than this from where it was


def _square(pts, stem):
    """One pass over a closed contour (straight lines only). Every short
    slanted edge between two longer edges is a corner cut: it is redrawn
    at exactly 45°, keeping its size; where a 45° cut does not fit the
    corner, the corner is left sharp (the cut is "covered")."""
    # merge points that lie on a straight edge (the chamfer leaves them)
    k = 0
    while len(pts) > 3 and k < len(pts):
        a, b, c = pts[k - 1], pts[k], pts[(k + 1) % len(pts)]
        u, v = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        lu, lv = math.hypot(*u), math.hypot(*v)
        if b == a or (lu and lv and u[0] * v[0] + u[1] * v[1] > 0
                      and abs(_cross(u, v)) / (lu * lv) < math.sin(math.radians(5))):
            pts = pts[:k] + pts[k + 1:]
        else:
            k += 1
    n = len(pts)
    out, i, changed = [], 0, False
    skip = set()
    while i < n:
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        e = (p2[0] - p1[0], p2[1] - p1[1])
        L = math.hypot(*e)
        if i in skip or L == 0 or L > min(1.25 * stem, CUT_MAX) or _axis(e) or abs(abs(e[0]) - abs(e[1])) <= 0.035 * L:
            if i not in skip:
                out.append(p1)
            i += 1
            continue
        a = (p1[0] - p0[0], p1[1] - p0[1])   # incoming edge
        b = (p3[0] - p2[0], p3[1] - p2[1])   # outgoing edge
        if max(math.hypot(*a), math.hypot(*b)) < L or not (_axis(a) or _axis(b)):
            # not a cut between two strokes (a notch, or part of a curve
            # between diagonals): leave it as it is
            out.append(p1); i += 1; continue
        den = _cross(a, b)
        if abs(den) < 1e-9 * (math.hypot(*a) * math.hypot(*b) or 1):
            out.append(p1); i += 1; continue  # parallel neighbours: not a corner
        t = _cross((p2[0] - p0[0], p2[1] - p0[1]), b) / den
        c = (p0[0] + t * a[0], p0[1] + t * a[1])  # the corner the cut replaced
        l1, l2 = math.dist(c, p1), math.dist(c, p2)
        room1, room2 = math.dist(c, p0) - 1, math.dist(c, p3) - 1
        if max(l1, l2) > min(stem, REACH_MAX) or room1 <= 0 or room2 <= 0:
            out.append(p1); i += 1; continue
        u = ((p0[0] - c[0]) / math.dist(c, p0), (p0[1] - c[1]) / math.dist(c, p0))
        v = ((p3[0] - c[0]) / math.dist(c, p3), (p3[1] - c[1]) / math.dist(c, p3))
        size = min(l1, l2)
        best = None
        for d in ((1, 1), (1, -1)):
            cu, cv = _cross(u, d), _cross(v, d)
            for s_, t_ in ((size, size * cu / cv if cv else None), (size * cv / cu if cu else None, size)):
                if s_ is None or t_ is None or s_ <= 0.5 or t_ <= 0.5:
                    continue
                if s_ > room1 or t_ > room2 or max(s_, t_) > 2.5 * size:
                    continue
                score = abs(s_ - t_)
                if best is None or score < best[0]:
                    best = (score, s_, t_)
        if best:
            _, s_, t_ = best
            A = (round(c[0] + s_ * u[0]), round(c[1] + s_ * u[1]))
            B = (round(c[0] + t_ * v[0]), round(c[1] + t_ * v[1]))
            out += [A, B]
        else:
            out.append((round(c[0]), round(c[1])))
        changed = True
        skip.add((i + 1) % n)
        if (i + 1) % n == 0 and out:
            out.pop(0)
        i += 1
    # drop repeated points
    clean = [q for k, q in enumerate(out) if q != out[k - 1]] if len(out) > 1 else out
    return clean, changed


def square_chamfers(f, stem):
    """Make every corner cut 45° in all simple glyphs (straight lines only)."""
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    glyf = f["glyf"]
    for name in f.getGlyphOrder():
        g = glyf[name]
        if g.isComposite() or g.numberOfContours <= 0:
            continue
        coords, ends, flags = g.getCoordinates(glyf)
        if any(not (fl & 1) for fl in flags):
            continue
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
        if _crossed(new, glyf) and not _crossed(g, glyf):
            continue  # the new outline would cross itself: keep the old one
        glyf[name] = new


def _crossed(g, glyf):
    """True if the outline crosses itself (its area changes when simplified)."""
    import pathops
    from fontTools.pens.areaPen import AreaPen
    a = AreaPen()
    g.draw(a, glyf)
    p = pathops.Path()
    g.draw(p.getPen(), glyf)
    b = AreaPen()
    pathops.simplify(p, clockwise=True).draw(b)
    return abs(abs(a.value) - abs(b.value)) > 3
