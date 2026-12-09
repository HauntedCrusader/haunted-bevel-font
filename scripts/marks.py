"""Accents and punctuation redrawn with straight lines only: horizontal,
vertical and 45°. Runs right after chamfer(), before add_western() and
add_greek() (which copy accents from á, ä, Ê, Ș… and so get the new ones).

Rajdhani draws every accented letter as one glyph, accent included, so each
letter is taken apart here: the contours that are not in the base letter are
the accent; they are replaced by the new accent, drawn in the same place.

style (Haunted Bevel uses square dots, wedge commas, the sharp tilde and
the tail cedilla — see MARKS in build.py): dict with
    dots     "tall" (Rajdhani's tall dot, kept) | "square"
    comma    "tail" (dot + a 45° tail)          | "wedge" (one 45° bar)
    tilde    "zigzag" (/‾\\_/) | "sharp" (/\\/) | "step" (_/‾)
    cedilla  "hook" (squared ʒ)                 | "tail" (stub + 45° tail)
"""
import math
import unicodedata
import pathops
from fontTools.pens.ttGlyphPen import TTGlyphPen
from extend import contornos, bbox, mover, horario

R2 = math.sqrt(2)


# ---------- shapes (polygons; clockwise = filled) ----------

def _union(cs):
    p = pathops.Path(); pen = p.getPen()
    for c in cs:
        if len(c) < 3:
            continue
        pen.moveTo(c[0]); [pen.lineTo(q) for q in c[1:]]; pen.closePath()
    p = pathops.simplify(p, clockwise=True)
    out, cur = [], None
    for verb, pts in p:
        if verb == pathops.PathVerb.MOVE: cur = [pts[0]]
        elif verb == pathops.PathVerb.LINE: cur.append(pts[0])
        elif verb == pathops.PathVerb.CLOSE:
            if cur and cur[0] == cur[-1]: cur.pop()
            if cur and len(cur) > 2: out.append(cur)
            cur = None
    return out


def rect(x0, y0, x1, y1, c=0):
    """Rectangle with 45° corner cuts of size c."""
    c = max(0, min(c, (x1 - x0) / 2.2, (y1 - y0) / 2.2))
    if c < 1:
        return horario([(x0, y0), (x0, y1), (x1, y1), (x1, y0)])
    return horario([(x0, y0 + c), (x0, y1 - c), (x0 + c, y1), (x1 - c, y1),
                    (x1, y1 - c), (x1, y0 + c), (x1 - c, y0), (x0 + c, y0)])


def bar45(xb, y0, y1, tw, rising=True):
    """A 45° bar between y0 and y1 with horizontal ends; xb = left x of the
    bottom end; tw = its horizontal thickness."""
    h = y1 - y0
    d = h if rising else -h
    return horario([(xb, y0), (xb + tw, y0), (xb + tw + d, y1), (xb + d, y1)])


def stroke(pts, w, chamfer=0):
    """Polyline of width w, mitred; 90° corners cut at 45° (size chamfer)."""
    if chamfer:
        pts = _cut_corners(pts, chamfer)
    h = w / 2
    def off(i, s):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        l = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / l * h * s, (x1 - x0) / l * h * s
        return (x0 + nx, y0 + ny), (x1 + nx, y1 + ny)
    def side(s):
        segs = [off(i, s) for i in range(len(pts) - 1)]
        out = [segs[0][0]]
        for (a0, a1), (b0, b1) in zip(segs, segs[1:]):
            d1 = (a1[0] - a0[0], a1[1] - a0[1]); d2 = (b1[0] - b0[0], b1[1] - b0[1])
            den = d1[0] * d2[1] - d1[1] * d2[0]
            if abs(den) < 1e-9:
                out.append(a1); continue
            t = ((b0[0] - a0[0]) * d2[1] - (b0[1] - a0[1]) * d2[0]) / den
            out.append((a0[0] + t * d1[0], a0[1] + t * d1[1]))
        out.append(segs[-1][1])
        return out
    return horario(side(1) + list(reversed(side(-1))))


def _cut_corners(pts, c):
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, n = pts[i - 1], pts[i], pts[i + 1]
        u = (a[0] - b[0], a[1] - b[1]); v = (n[0] - b[0], n[1] - b[1])
        lu, lv = math.hypot(*u), math.hypot(*v)
        if abs(u[0] * v[0] + u[1] * v[1]) < 1e-6 * lu * lv and min(lu, lv) > 2 * c:  # right angle
            out += [(b[0] + u[0] / lu * c, b[1] + u[1] / lu * c), (b[0] + v[0] / lv * c, b[1] + v[1] / lv * c)]
        else:
            out.append(b)
    out.append(pts[-1])
    return out


def rotate180(cs, cx, cy):
    return [[(2 * cx - x, 2 * cy - y) for x, y in c] for c in cs]


def flip_v(cs, cy):
    return [list(reversed([(x, 2 * cy - y) for x, y in c])) for c in cs]


def flip_h(cs, cx):
    return [list(reversed([(2 * cx - x, y) for x, y in c])) for c in cs]


# ---------- the system ----------

class Marks:
    def __init__(self, f, style):
        self.f, self.s = f, style
        self.gs = f.getGlyphSet(); self.cmap = f.getBestCmap()
        b = bbox(self.C("l")); self.stem = b[2] - b[0]
        self.t = round(self.stem * 0.85)            # stroke of the accents
        self.tw = round(self.t * R2)                # its width along a 45° bar
        p = bbox(self.C(".")); self.dw, self.dh = p[2] - p[0], p[3] - p[1]   # Rajdhani's dot
        self.cut = max(4, round(self.stem * 0.18))  # corner cut of dots and bars

    def C(self, ch):
        return contornos(self.gs, self.cmap[ord(ch)])

    # ---- dots ----
    def dot(self, cx, y0, y1=None):
        """A dot centred on cx, standing on y0 (or centred between y0, y1)."""
        if self.s["dots"] == "square":
            w = self.dw; h = self.dw
        else:
            w = self.dw; h = self.dh
        if y1 is not None:
            cy = (y0 + y1) / 2; y0 = cy - h / 2
        return rect(cx - w / 2, y0, cx + w / 2, y0 + h, self.cut)

    def comma(self, x_right, y_top, y_bottom):
        """Comma whose ink ends at x_right, from y_top down to y_bottom."""
        w = self.dw
        if self.s["comma"] == "wedge":
            tw = round(w * 0.85)
            h = min(y_top - y_bottom, round(w * 1.35))   # short: at 45° a tall comma gets wide
            return [bar45(x_right - tw - h, y_top - h, y_top, tw)]
        # dot + 45° tail out of its bottom-right
        h = self.dh if self.s["dots"] == "tall" else w
        top = y_top; dot_bottom = top - h
        tail_w = round(w * 0.62)
        y_tail_top = dot_bottom + h * 0.45
        tail = bar45(x_right - tail_w - (y_tail_top - y_bottom), y_bottom, y_tail_top, tail_w)
        return _union([rect(x_right - w, dot_bottom, x_right, top, self.cut), tail])

    # ---- accents, drawn in the box of the old one ----
    def acute(self, box, rising=True):
        X0, Y0, X1, Y1 = box
        h = round((Y1 - Y0) * 0.8)
        width = h + self.tw
        cx = (X0 + X1) / 2
        if rising:
            return [bar45(cx - width / 2, Y0, Y0 + h, self.tw, True)]
        return [bar45(cx + width / 2 - self.tw, Y0, Y0 + h, self.tw, False)]

    def circumflex(self, box, up=True):
        X0, Y0, X1, Y1 = box
        h = round((Y1 - Y0) * 0.8)
        cx = (X0 + X1) / 2
        tw = self.tw
        left = bar45(cx - h - tw / 2, Y0, Y0 + h, tw, True)
        right = bar45(cx + h - tw / 2, Y0, Y0 + h, tw, False)
        cs = _union([left, right])
        return cs if up else flip_v(cs, Y0 + h / 2)

    def tilde(self, box):
        X0, Y0, X1, Y1 = box
        H = Y1 - Y0; W = X1 - X0
        t = self.t
        kind = self.s["tilde"]
        if kind == "step":
            hc = max(H - t, t)
            run = max(W - t * 0.5, 3 * hc)
            a = (run - hc) / 2
            x = (X0 + X1) / 2 - run / 2; y = Y0 + t / 2
            pts = [(x, y), (x + a, y), (x + a + hc, y + hc), (x + run, y + hc)]
            return [stroke(pts, t)]
        hc = max(H - self.tw, t * 0.9)
        if kind == "sharp":   # fill the width of the old tilde (the ASCII ~ is wide)
            hc = max(min((W - self.tw) / 3, H), t * 0.9)
        flat = 0 if kind == "sharp" else max(0, (W - self.tw - 3 * hc) / 2)
        if kind == "zigzag":
            flat = max(flat, t * 0.6)
        run = 3 * hc + 2 * flat
        x = (X0 + X1) / 2 - run / 2; y = Y0 + self.tw / 2
        pts = [(x, y), (x + hc, y + hc), (x + hc + flat, y + hc), (x + 2 * hc + flat, y),
               (x + 2 * hc + 2 * flat, y), (x + 3 * hc + 2 * flat, y + hc)]
        pts = [p for k, p in enumerate(pts) if k == 0 or p != pts[k - 1]]
        return [stroke(pts, t)]

    def dieresis(self, box, n_old):
        X0, Y0, X1, Y1 = box
        gap = (X1 - X0) - 2 * self.dw
        cxs = [X0 + self.dw / 2, X1 - self.dw / 2]
        return [self.dot(cx, Y0, Y1) for cx in cxs]

    def dot_above(self, box):
        X0, Y0, X1, Y1 = box
        return [self.dot((X0 + X1) / 2, Y0, Y1)]

    def ring(self, box):
        X0, Y0, X1, Y1 = box
        s = min(X1 - X0, Y1 - Y0)
        cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
        t = self.t * 0.85
        outer = rect(cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2, s * 0.3)
        inner = list(reversed(rect(cx - s / 2 + t, cy - s / 2 + t, cx + s / 2 - t, cy + s / 2 - t, max(2, s * 0.3 - t * 0.41))))
        return [outer, inner]

    def breve(self, box):
        X0, Y0, X1, Y1 = box
        h = Y1 - Y0
        t = min(self.t, h * 0.5)          # heavy weights: a lighter stroke, so the cup stays open
        w = max(min(X1 - X0, h * 2.2), t * 3.4)
        cx = (X0 + X1) / 2
        x0, x1 = cx - w / 2 + t / 2, cx + w / 2 - t / 2
        y0, y1 = Y0 + t / 2, Y0 + max(h * 0.85, t * 1.6)
        return [stroke([(x0, y1), (x0, y0), (x1, y0), (x1, y1)], t, chamfer=min(t * 0.9, (x1 - x0) / 3))]

    def macron(self, box):
        X0, Y0, X1, Y1 = box
        return [rect(X0, Y0, X1, Y1, self.cut)]

    def double_acute(self, box):
        X0, Y0, X1, Y1 = box
        h = round((Y1 - Y0) * 0.8)
        one = h + self.tw; gap = round(self.tw * 0.45)
        total = 2 * one + gap
        x = (X0 + X1) / 2 - total / 2
        return [bar45(x, Y0, Y0 + h, self.tw), bar45(x + one + gap, Y0, Y0 + h, self.tw)]

    def cedilla(self, cx, y_top, y_bottom):
        t = self.t
        if self.s["cedilla"] == "tail":
            ym = y_top - (y_top - y_bottom) * 0.35
            drop = ym - y_bottom - t / 2
            return [stroke([(cx, y_top), (cx, ym), (cx - drop, ym - drop)], t)]
        # squared ʒ: down, right, down, left
        h = y_top - y_bottom
        w = h * 0.55
        a = (cx, y_top); b = (cx, y_top - h * 0.38)
        c = (cx + w * 0.55, b[1]); d = (c[0], y_bottom + t / 2); e = (cx - w * 0.45, d[1])
        return [stroke([a, b, c, d, e], t, chamfer=t * 0.7)]

    def ogonek(self, x, y_top, y_bottom):
        t = self.t
        ym = y_top - (y_top - y_bottom) * 0.4
        drop = ym - y_bottom - t / 2
        return [stroke([(x, y_top), (x, ym), (x + drop, ym - drop)], t)]


# ---------- applying it ----------

def _key(c):
    b = bbox([c]); return tuple(round(v / 3) for v in b)


def _write(f, name, cs, advance=None):
    pen = TTGlyphPen(None)
    for c in cs:
        pen.moveTo((round(c[0][0]), round(c[0][1])))
        for x, y in c[1:]:
            pen.lineTo((round(x), round(y)))
        pen.closePath()
    g = pen.glyph(); g.recalcBounds(f["glyf"]); f["glyf"][name] = g
    adv = advance if advance is not None else f["hmtx"][name][0]
    f["hmtx"][name] = (adv, getattr(g, "xMin", 0))   # lsb must match the new outline


LATVIAN = set("GgKkLlNnRr")


def apply(f, style):
    m = Marks(f, style)
    cmap = f.getBestCmap()
    C = m.C
    done = {}
    # the shapes of Rajdhani's dots, before anything is redrawn
    dot_shapes = [(m.dw, m.dh)]
    for ch in "i÷":
        for c in C(ch):
            b = bbox([c])
            if b[3] - b[1] < 200 and b[2] - b[0] <= (b[3] - b[1]) * 1.2:   # dots, not the bar of ÷
                dot_shapes.append((b[2] - b[0], b[3] - b[1]))

    # punctuation -------------------------------------------------------
    p = bbox(C(".")); x0, x1 = p[0], p[2]; cxp = (x0 + x1) / 2
    period = [m.dot(cxp, 0)]
    dot_top = bbox(period)[3]
    comma_bottom = bbox(C(","))[1] * (0.75 if style["comma"] == "wedge" else 0.85)
    comma = m.comma(x1, dot_top, comma_bottom)
    done["."] = period
    done[","] = comma
    cb = bbox(C(":")); done[":"] = period + [m.dot(cxp, cb[3] - bbox(period)[3])]
    done[";"] = comma + [m.dot(cxp, cb[3] - bbox(period)[3])]
    eb = bbox(C("…")); gapx = (eb[2] - eb[0] - 3 * m.dw) / 2
    done["…"] = [m.dot(eb[0] + m.dw / 2 + k * (m.dw + gapx), 0) for k in range(3)]
    mb = bbox(C("·")); done["·"] = [m.dot(cxp - p[0] + mb[0], mb[1], mb[3])]
    # quotes: the comma, raised; the opening ones turned round
    qb = bbox(C("’")); q_top = qb[3]; q_bot = q_top - (dot_top - comma_bottom)
    q = mover(m.comma(qb[2], q_top, q_bot), 0, 0)
    qbb = bbox(q)
    done["’"] = q
    done["‘"] = rotate180(q, (qbb[0] + qbb[2]) / 2, (qbb[1] + qbb[3]) / 2)
    dq = bbox(C("”")); sep = dq[2] - qb[2]
    done["”"] = q + mover(q, sep, 0)
    done["“"] = done["‘"] + mover(done["‘"], sep, 0)
    base_c = mover(comma, qb[2] - x1, 0)
    done["‚"] = base_c
    done["„"] = base_c + mover(base_c, sep, 0)
    sq = bbox(C("'")); done["'"] = [rect(sq[0], sq[1], sq[0] + m.dw * 0.9, sq[3], m.cut)]
    dq2 = bbox(C('"')); done['"'] = [rect(dq2[0], dq2[1], dq2[0] + m.dw * 0.9, dq2[3], m.cut),
                                     rect(dq2[2] - m.dw * 0.9, dq2[1], dq2[2], dq2[3], m.cut)]
    # ! ? ¡ ¿ : new dots
    for ch in "!?¡¿":
        cs = C(ch)
        small = min(cs, key=lambda c: (bbox([c])[2] - bbox([c])[0]) * (bbox([c])[3] - bbox([c])[1]))
        b = bbox([small])
        rest = [c for c in cs if c is not small]
        if ch in "!?":
            new = m.dot((b[0] + b[2]) / 2, b[1])
        else:
            new = m.dot((b[0] + b[2]) / 2, b[3] - (m.dh if style["dots"] == "tall" else m.dw))
        done[ch] = rest + [new]
    # i, j: the dot
    for ch in "ij":
        cs = C(ch); top = max(cs, key=lambda c: bbox([c])[1]); b = bbox([top])
        done[ch] = [c for c in cs if c is not top] + [m.dot((b[0] + b[2]) / 2, b[1], b[3])]
    # guillemets, asterisk, parentheses, braces
    t = m.t
    for ch, double in (("‹", False), ("«", True)):
        b = bbox(C(ch)); h = (b[3] - b[1]) / 2 - t * 0.6; cy = (b[1] + b[3]) / 2
        def chevron(x):
            return stroke([(x + h, cy + h), (x, cy), (x + h, cy - h)], t)
        x = b[0] + t * 0.5
        cs = [chevron(x)]
        if double:
            cs.append(chevron(x + h + t * 1.1))
        done[ch] = cs
        mid = (b[0] + b[2]) / 2
        done[{"‹": "›", "«": "»"}[ch]] = flip_h(cs, mid)
    b = bbox(C("*")); L = (b[3] - b[1]) / 2; cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    d = L / R2 * 0.95
    done["*"] = _union([stroke([(cx, cy - L + t / 2), (cx, cy + L - t / 2)], t),
                        stroke([(cx - d, cy - d), (cx + d, cy + d)], t),
                        stroke([(cx - d, cy + d), (cx + d, cy - d)], t)])
    b = bbox(C("(")); xl, xr = b[0] + t / 2, b[2] - t / 2; a = xr - xl
    paren = stroke([(xr, b[3] - t / 2), (xl, b[3] - t / 2 - a), (xl, b[1] + t / 2 + a), (xr, b[1] + t / 2)], t)
    done["("] = [paren]; done[")"] = flip_h([paren], (b[0] + b[2]) / 2)
    b = bbox(C("{")); xl, xr = b[0] + t / 2, b[2] - t / 2; xm = (xl + xr) / 2; a = xr - xm; mid = (b[1] + b[3]) / 2
    brace = stroke([(xr, b[3] - t / 2), (xm, b[3] - t / 2 - a), (xm, mid + a), (xl, mid),
                    (xm, mid - a), (xm, b[1] + t / 2 + a), (xr, b[1] + t / 2)], t)
    done["{"] = [brace]; done["}"] = flip_h([brace], (b[0] + b[2]) / 2)

    if style["comma"] == "wedge":
        # the dot of ; sits over the top of its comma
        cb_ = bbox(comma); top_mid = cb_[2] - round(m.dw * 0.85) / 2
        done[";"] = comma + [m.dot(top_mid, cb[3] - bbox(period)[3])]
    hm = f["hmtx"]
    for ch, cs in done.items():
        name = cmap[ord(ch)]
        adv = None
        if style["comma"] == "wedge" and ch in ",;‚„’‘”“":
            # a 45° comma leans left: give it its own room instead of
            # letting it run into the letter before
            old_b = bbox(C(ch)); lsb, rsb = old_b[0], hm[name][0] - old_b[2]
            nb = bbox(cs)
            cs = mover(cs, lsb - nb[0], 0)
            adv = round(lsb + (nb[2] - nb[0]) + rsb)
        _write(f, name, cs, adv)

    # Rajdhani's dots left in other glyphs (ĳ, ŀ, Ŀ, ÷…): same shape, new dot
    if style["dots"] == "square":
        shapes = dot_shapes
        gs0 = f.getGlyphSet()
        for cp, name in cmap.items():
            if chr(cp) in done or chr(cp) in "ij":
                continue
            cs = contornos(gs0, name)
            hit = False
            out = []
            boxes = [bbox([c]) for c in cs]
            def alone(k):   # a dot stands apart: its box meets no other contour's
                b = boxes[k]
                return all(o[2] < b[0] or o[0] > b[2] or o[3] < b[1] or o[1] > b[3]
                           for j, o in enumerate(boxes) if j != k)
            for k, c in enumerate(cs):
                b = boxes[k]; w, h = b[2] - b[0], b[3] - b[1]
                if len(cs) > 1 and alone(k) and any(abs(w - sw) <= 4 and abs(h - sh) <= 6 for sw, sh in shapes):
                    out.append(m.dot((b[0] + b[2]) / 2, b[1], b[3])); hit = True
                else:
                    out.append(c)
            if hit:
                _write(f, name, out)

    # accents -------------------------------------------------------------
    gs = f.getGlyphSet()
    spacing = {"´": "́", "`": "̀", "ˆ": "̂", "ˇ": "̌", "˜": "̃",
               "~": "̃", "^": "̂", "¨": "̈", "˙": "̇", "˚": "̊",
               "˘": "̆", "¯": "̄", "˝": "̋", "¸": "̧", "˛": "̨"}
    for cp in sorted(cmap):
        ch = chr(cp)
        if ch in spacing:
            mark, base, accented = spacing[ch], None, True
        else:
            d = unicodedata.normalize("NFD", ch)
            if len(d) < 2 or not (0x00C0 <= cp < 0x0250 or 0x1E00 <= cp < 0x1F00):
                continue
            mark, base = d[1], d[0]
        name = cmap[cp]
        cs = contornos(gs, name)
        if ch in spacing:
            keep, extra = [], cs
        else:
            bch = {"i": "ı", "j": "ȷ"}.get(base, base) if ch != "İ" else base
            if ord(bch) not in cmap:
                continue
            bcs = contornos(gs, cmap[ord(bch)])
            bkeys = {_key(c) for c in bcs}
            bb = bbox(bcs)
            def inside(c, pad=15):
                b = bbox([c])
                return b[0] >= bb[0] - pad and b[1] >= bb[1] - pad and b[2] <= bb[2] + pad and b[3] <= bb[3] + pad
            keep = [c for c in cs if _key(c) in bkeys or inside(c)]
            extra = [c for c in cs if not (_key(c) in bkeys or inside(c))]
        box = bbox(extra) if extra else None
        new = None
        if mark == "̧" or mark == "̨":   # cedilla / ogonek
            if ch in spacing:
                b = box; cx = (b[0] + b[2]) / 2
                new = m.cedilla(cx, b[3], b[1]) if mark == "̧" else m.ogonek(b[0] + t / 2, b[3], b[1])
            elif mark == "̧" and base in LATVIAN:
                if box and box[1] > 0:   # ģ: turned comma above
                    c2 = m.comma(box[2], box[3], box[1])
                    cb2 = bbox(c2); new = rotate180(c2, (cb2[0] + cb2[2]) / 2, (cb2[1] + cb2[3]) / 2)
                else:
                    new = m.comma(box[2], box[3], box[1])
            else:
                keep = bcs   # the mark was drawn into the letter: rebuild from the plain letter
                b = bbox(bcs)
                if mark == "̧":
                    cxb = (b[0] + b[2]) / 2
                    new = m.cedilla(cxb, m.t * 0.6, -round(m.dh * 1.25))
                else:
                    xr = b[2] - m.stem / 2 if base in "aAeEuU" else (b[0] + b[2]) / 2
                    if base in "iIį":
                        xr = (b[0] + b[2]) / 2
                    new = m.ogonek(xr, m.t * 0.6, -round(m.dh * 1.0))
        elif extra:
            if mark == "́": new = m.acute(box, True)
            elif mark == "̀": new = m.acute(box, False)
            elif mark == "̂": new = m.circumflex(box, True)
            elif mark == "̌":
                if not ch in spacing and base in "dlLt":   # ď ľ Ľ ť: the caron is an apostrophe
                    new = m.comma(box[2], box[3], box[1] + (box[3] - box[1]) * 0.15)
                    gap = m.stem * 0.6
                    push = bbox(keep)[2] + gap - bbox(new)[0]
                    if push > 0:   # its tail must not run into the letter
                        new = mover(new, push, 0)
                else:
                    new = m.circumflex(box, False)
            elif mark == "̃": new = m.tilde(box)
            elif mark == "̈": new = m.dieresis(box, len(extra))
            elif mark == "̇": new = m.dot_above(box)
            elif mark == "̊": new = m.ring(box)
            elif mark == "̆": new = m.breve(box)
            elif mark == "̄": new = m.macron(box)
            elif mark == "̋": new = m.double_acute(box)
            elif mark == "̦": new = m.comma(box[2], box[3], box[1])
        if new is None:
            continue
        rebuilt = keep is not None and not ch in spacing and len(keep) and keep is bcs
        # the letter's own contours stay exactly as they were (other steps
        # find the accent by comparing with the plain letter)
        nb, kb = bbox(new), bbox(keep) if keep else None
        touches = kb and not (nb[2] < kb[0] or nb[0] > kb[2] or nb[3] < kb[1] or nb[1] > kb[3])
        _write(f, name, _union(keep + new) if (rebuilt or touches) else keep + _union(new))
    return m
