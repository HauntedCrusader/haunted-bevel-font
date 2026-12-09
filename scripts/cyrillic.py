"""Cyrillic for Haunted Bevel: the Cyrillic block (U+0400–04FF) and the
Cyrillic Supplement (U+0500–052F).

Built from the font's own parts after chamfering and after marks.py, so
every outline is straight lines and the cuts follow the same rules:

- letters that Cyrillic shares with Latin (А В Е К М Н О Р С Т Х Ѕ І Ј,
  а е о р с у х ѕ і ј, Ѐ Ё Ї ѐ ё ї ћ) point to the Latin glyphs;
- the rest of the capitals are drawn with the measurements of H, E, O, N,
  K, P (stem, bar, corner cuts, crossbar height, diagonal thickness);
- most lowercase letters are small capitals: the capital is scaled to the
  x-height and then thickened back, so stems and bars keep their weight;
- б, ф, ђ have their own lowercase forms.

Sidebearings come from the Latin letters with the same kind of side
(stem, round, bowl, diagonal…), so Cyrillic and Latin space alike."""
import math
import pathops
from extend import (contornos, bbox, mover, espelhar_h, area, horario, girar,
                    polilinha, para_path, write_glyphs)


# ---------- geometry ----------
def rc(x0, y0, x1, y1, bl=0, br=0, tr=0, tl=0):
    """Rectangle with its own 45° cut on each corner, clockwise."""
    pts = [(x0, y0 + bl), (x0, y1 - tl), (x0 + tl, y1), (x1 - tr, y1),
           (x1, y1 - tr), (x1, y0 + br), (x1 - br, y0), (x0 + bl, y0)]
    out = []
    for p in pts:
        if not out or (abs(p[0] - out[-1][0]) > 1e-6 or abs(p[1] - out[-1][1]) > 1e-6):
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) < 1e-6 and abs(out[0][1] - out[-1][1]) < 1e-6:
        out.pop()
    return out


def furo(*a, **k):
    """Same as rc, counter-clockwise (a counter)."""
    return list(reversed(rc(*a, **k)))



def _de_path(r):
    cs, cur = [], None
    for verb, pts in r:
        if verb == pathops.PathVerb.MOVE: cur = [pts[0]]
        elif verb == pathops.PathVerb.LINE: cur.append(pts[0])
        elif verb == pathops.PathVerb.CLOSE:
            if cur and cur[0] == cur[-1]: cur.pop()
            if cur and len(cur) > 2: cs.append(cur)
            cur = None
    return cs


def op(a, b, kind):
    k = {'u': pathops.PathOp.UNION, 'i': pathops.PathOp.INTERSECTION,
         'd': pathops.PathOp.DIFFERENCE}[kind]
    return _de_path(pathops.op(para_path(a), para_path(b), k, clockwise=True))


def uniao(cs):
    p = para_path(cs)
    p.simplify(clockwise=True)
    return _de_path(p)


def flip_v(cs, eixo):
    return [list(reversed([(x, 2 * eixo - y) for x, y in c])) for c in cs]


def escalar_xy(cs, sx, sy, ox=0, oy=0):
    return [[(ox + (x - ox) * sx, oy + (y - oy) * sy) for x, y in c] for c in cs]


def engordar_xy(cs, ax, ay):
    """Move every edge outwards: vertical edges by ax, horizontal edges by ay,
    slanted edges so that their horizontal shift is ax (+ ay·|dy/dx|)."""
    out = []
    for pts in cs:
        n = len(pts); res = []

        def lin(i):
            (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
            l = math.hypot(x1 - x0, y1 - y0) or 1
            nx, ny = -(y1 - y0) / l, (x1 - x0) / l
            d = ax * abs(nx) + ay * abs(ny)
            return (x0 + nx * d, y0 + ny * d), (x1 - x0, y1 - y0), (nx, ny), d
        for i in range(n):
            p1, d1, n1, e1 = lin(i - 1); p2, d2, n2, e2 = lin(i)
            den = d1[0] * d2[1] - d1[1] * d2[0]
            q = pts[i]
            if abs(den) < 1e-6:
                res.append((q[0] + n2[0] * e2, q[1] + n2[1] * e2)); continue
            t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
            x, y = p1[0] + t * d1[0], p1[1] + t * d1[1]
            if math.hypot(x - q[0], y - q[1]) > 2.5 * max(ax, ay, 1):
                res.append((q[0] + n1[0] * e1, q[1] + n1[1] * e1))
                res.append((q[0] + n2[0] * e2, q[1] + n2[1] * e2))
            else:
                res.append((x, y))
        out.append(res)
    return out


def snap45(cs, ang):
    """After scaling x and y by different amounts, corner cuts that were 45°
    lie at `ang` degrees: redraw them at 45° between their horizontal and
    vertical neighbours."""
    def eixo(p, q): return abs(p[0] - q[0]) < 1e-6 or abs(p[1] - q[1]) < 1e-6
    out = []
    for c in cs:
        c = list(c); n = len(c); novo = list(c)
        for i in range(n):
            p0, p1, p2, p3 = c[i - 1], c[i], c[(i + 1) % n], c[(i + 2) % n]
            if eixo(p1, p2) or not (eixo(p0, p1) and eixo(p2, p3)): continue
            a = math.degrees(math.atan2(abs(p2[1] - p1[1]), abs(p2[0] - p1[0])))
            if abs(a - ang) > 3: continue
            hor0 = abs(p0[1] - p1[1]) < 1e-6; hor3 = abs(p2[1] - p3[1]) < 1e-6
            if hor0 == hor3:  # between two parallel edges: keep the lower/left end, move the other
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                if not hor0:   # two verticals: make |dy| = |dx|
                    j = i if p1[1] > p2[1] else (i + 1) % n; o_ = p2 if j == i else p1
                    novo[j] = (novo[j][0], o_[1] + abs(dx))
                else:
                    j = i if p1[0] > p2[0] else (i + 1) % n; o_ = p2 if j == i else p1
                    novo[j] = (o_[0] + abs(dy), novo[j][1])
                continue
            q = (p2[0], p1[1]) if hor0 else (p1[0], p2[1])   # the sharp corner
            L = (abs(p2[0] - p1[0]) + abs(p2[1] - p1[1])) / 2
            def para(a, b):  # step of length L from q back towards a (b is q's side)
                dx, dy = a[0] - q[0], a[1] - q[1]; l = math.hypot(dx, dy) or 1
                return (q[0] + dx / l * L, q[1] + dy / l * L)
            novo[i] = para(p0, p1); novo[(i + 1) % n] = para(p3, p2)
        out.append(novo)
    return out


def cortes_limpos(cs, barra):
    """x positions where the outline is crossed only by horizontal bars (the
    glyph can be widened there without bending anything): the middle of
    each such stretch between 15% and 85% of the width."""
    b = bbox(cs); w = b[2] - b[0]
    def limpo(x):
        for c in cs:
            for i in range(len(c)):
                (x0, y0), (x1, y1) = c[i], c[(i + 1) % len(c)]
                if abs(x0 - x) < 12 or (x0 - x) * (x1 - x) < 0 and abs(y1 - y0) > 1e-6:
                    return False
        ys = cortes_v(cs, x)
        return bool(ys) and all(ys[i + 1] - ys[i] <= barra for i in range(0, len(ys) - 1, 2))
    xs = [b[0] + w * (0.15 + 0.7 * i / 140) for i in range(141)]
    grupos, cur = [], []
    for x in xs:
        if limpo(x): cur.append(x)
        elif cur: grupos.append(cur); cur = []
    if cur: grupos.append(cur)
    return [g[len(g) // 2] for g in grupos]


def cortes_v(cs, x):
    """y of every crossing between the outline and the vertical line at x."""
    ys = []
    for c in cs:
        for i in range(len(c)):
            (x0, y0), (x1, y1) = c[i], c[(i + 1) % len(c)]
            if (x0 - x) * (x1 - x) < 0:
                ys.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
    return sorted(ys)


def cortes_h(cs, y):
    xs = []
    for c in cs:
        for i in range(len(c)):
            (x0, y0), (x1, y1) = c[i], c[(i + 1) % len(c)]
            if (y0 - y) * (y1 - y) < 0:
                xs.append(x0 + (x1 - x0) * (y - y0) / (y1 - y0))
    return sorted(xs)


def canto(c, lado='x'):
    """Size of the cut on the bottom-left corner of a contour."""
    b = bbox([c])
    return min(x for x, y in c if abs(y - b[1]) < 0.6) - b[0]


# ---------- the alphabet ----------
def add_cyrillic(f):
    gs = f.getGlyphSet(); cmap = f.getBestCmap(); hmtx = f['hmtx']
    G = lambda ch: cmap[ord(ch)]
    C = lambda ch: [list(c) for c in contornos(gs, G(ch))]
    adv = lambda ch: hmtx[G(ch)][0]
    def lsb(ch): return bbox(C(ch))[0]
    def rsb(ch): return adv(ch) - bbox(C(ch))[2]
    ink = lambda ch: (lambda b: b[2] - b[0])(bbox(C(ch)))

    cap, xh = f['OS/2'].sCapHeight, f['OS/2'].sxHeight
    lb = bbox(C('l')); v = lb[2] - lb[0]; asc = lb[3]
    desc = bbox(C('p'))[1]
    E = C('E'); bE = bbox(E)
    ys = cortes_v(E, (bE[0] + v + bE[2]) / 2); t = ys[1] - ys[0]
    H = C('H'); bH = bbox(H); W = bH[2] - bH[0]
    ys = cortes_v(H, (bH[0] + bH[2]) / 2); barH = (ys[0], ys[1])
    O = C('O'); oo = max(O, key=lambda c: abs(area(c))); oi = min(O, key=lambda c: abs(area(c)))
    R = canto(oo); r = canto(oi)
    c = max(3, round(t * 0.12))
    Rc = min(R * 0.8, (v + t) * 0.6)   # outer cut where a stem turns into a bar (Ч, Ђ)
    N = C('N'); bN = bbox(N)
    dvN = cap - min(y for y in cortes_v(N, bN[0] + v + 1) if y > cap / 3)
    dxN = bN[2] - bN[0] - 2 * v
    T_diag = dvN * dxN / math.hypot(dxN, cap - dvN)   # thickness of the diagonal
    n_ = C('n'); bn = bbox(n_)
    # the 45° notch where the shoulder of n leaves the stem
    pn = max(n_, key=lambda c_: abs(area(c_)))
    k_n = max(xh - p[1] for p, q in zip(pn, pn[1:] + pn[:1])
              if abs(q[1] - xh) < 1 and p[1] < xh - 20 and q[0] > p[0] > bn[0] + v - 6)
    wE, wB, wO, wC = ink('E'), ink('B'), ink('O'), ink('C')
    dd = round(-desc * 0.75)        # depth of the tails of Д Ц Щ Џ Ђ
    dd_l = round(-desc * 0.8)      # the same for the lowercase
    up = round(cap * 0.16)          # upturn of Ґ
    up_l = round(xh * 0.25)
    # small capitals: scale to the x-height, then thicken back to the same stem
    sy = (xh - t) / (cap - t); ay = t * (1 - sy) / 2
    sx = ink('n') / W; ax = v * (1 - sx) / 2
    # sidebearings (capitals); the lowercase take them × fl
    S = lsb('H'); Rd = lsb('O'); Bw = rsb('B'); Kd = rsb('K'); Er = rsb('E')
    Cr = rsb('C'); Rl = rsb('R'); Tl = lsb('T')
    fl = lsb('n') / S

    novos, mapa = {}, {}

    def glifo(cp, cs, l, rr, nome=None):
        cs = uniao(cs)
        b = bbox(cs); cs = mover(cs, l - b[0], 0)
        nome = nome or f'uni{cp:04X}'
        novos[nome] = (cs, round(b[2] - b[0] + l + rr)); mapa[cp] = nome
        return cs

    def alias(cp, ch):
        mapa[cp] = G(ch)

    # ---- capitals (x from 0; height `h` so the same code makes the small caps) ----
    def Ge(h=cap, d=dd, u=up):  # Г
        return [rc(0, 0, v, h, bl=c, br=c, tl=c), rc(0, h - t, wE, h, tl=c, tr=c, br=c)]

    def Gup(h=cap, d=dd, u=up):  # Ґ
        return Ge(h) + [rc(wE - v, h - t, wE, h + u, tl=c, tr=c)]

    def Pe(h=cap, d=dd, u=up):  # П
        return [rc(0, 0, v, h, bl=c, br=c, tl=c), rc(W - v, 0, W, h, bl=c, br=c, tr=c),
                rc(0, h - t, W, h, tl=c, tr=c)]

    def cup(w, h, stems):  # Ш-like: stems standing on a base bar
        cs = [rc(0, 0, w, t, bl=c, br=c)]
        for x in stems:
            cs.append(rc(x, 0, x + v, h, tl=c, tr=c))
        return cs

    def Tse(h=cap, d=dd, u=up):  # Ц
        return cup(W, h, [0, W - v]) + [rc(W, -d, W + v, t, bl=c, br=c), rc(0, 0, W + v, t, bl=c, br=c)]

    wSh = W * 1.42
    def Sha(h=cap, d=dd, u=up):  # Ш
        return cup(wSh, h, [0, wSh / 2 - v / 2, wSh - v])

    def Shcha(h=cap, d=dd, u=up):  # Щ
        return Sha(h) + [rc(0, 0, wSh + v, t, bl=c, br=c), rc(wSh, -d, wSh + v, t, bl=c, br=c)]

    def Dzhe(h=cap, d=dd, u=up):  # Џ
        return cup(W, h, [0, W - v]) + [rc(W / 2 - v / 2, -d, W / 2 + v / 2, t, bl=c, br=c)]

    aD = W * 0.1; wD = W + 2 * aD
    def De(h=cap, d=dd, u=up):  # Д: house with feet
        a = aD
        return [rc(0, -d, v, t, bl=c, br=c), rc(wD - v, -d, wD, t, bl=c, br=c),
                rc(0, 0, wD, t),
                rc(a, 0, a + v, h, tl=c), rc(wD - a - v, 0, wD - a, h, tr=c),
                rc(a, h - t, wD - a, h, tl=c, tr=c)]

    aL = max(v * 1.2, cap * 0.13)
    def El(h=cap, d=dd, u=up, w=None, a=None):  # Л: left leg kicks out at 45° at the foot
        a = aL if a is None else a; w = a + W if w is None else w
        xc = a + v / 2
        ky = a - 0.2071 * v
        leg = polilinha([(xc, h + v), (xc, ky), (xc - ky - v * 2, -v * 2)], v)
        leg = op(leg, [rc(-v * 4, 0, w, h)], 'i')
        return leg + [rc(a, h - t, w, h, tl=c, tr=c), rc(w - v, 0, w, h, bl=c, br=c, tr=c)]

    # bowl of Ь = the bowl of P turned upside down
    P = C('P'); bP = bbox(P)
    soft = mover(flip_v(P, cap / 2), -bP[0], 0)
    wSoft = bP[2] - bP[0]
    bowl_top = max(y for y in cortes_v(soft, wSoft * 0.6) if y < cap * 0.8)  # top of the bowl

    def Soft(h=cap, d=dd, u=up):  # Ь
        return [list(c_) for c_ in soft]

    def Hard(h=cap, d=dd, u=up):  # Ъ
        fl_ = W * 0.32
        return mover(soft, fl_, 0) + [rc(0, cap - t, fl_ + v, cap, bl=c, tl=c)]

    def Yeru(h=cap, d=dd, u=up):  # Ы
        gap = (S + lsb('H')) * 0.62 + v * 0.3
        x = wSoft + gap
        return [list(c_) for c_ in soft] + [rc(x, 0, x + v, cap, bl=c, br=c, tl=c, tr=c)]

    def Be(h=cap, d=dd, u=up):  # Б
        return [list(c_) for c_ in soft] + [rc(0, cap - t, wE, cap, tl=c, tr=c, br=c)]

    def Lje(h=cap, d=dd, u=up):  # Љ
        wl = aL + W * 0.86
        return El(w=wl) + mover(soft, wl - v, 0)

    def Nje(h=cap, d=dd, u=up):  # Њ
        x1 = W * 0.78 - v
        return ([rc(0, 0, v, cap, bl=c, br=c, tl=c, tr=c), rc(x1, 0, x1 + v, cap, tl=c, tr=c)]
                + mover(soft, x1, 0) + [rc(v / 2, bowl_top - t, x1 + v, bowl_top)])

    def I_(h=cap, d=dd, u=up):  # И (N turned around, measured diagonal)
        dx = W - 2 * v
        lo, hi = 1.0, cap * 0.9   # vertical thickness that gives the same diagonal weight
        for _ in range(60):
            m = (lo + hi) / 2
            if m * dx / math.hypot(dx, cap - m) < T_diag: lo = m
            else: hi = m
        dv = lo
        def at(x, y0, y1):  # point on the line from (v, y0) to (W - v, y1)
            return (x, y0 + (y1 - y0) * (x - v) / dx)
        x0, x1 = v * 0.35, W - v * 0.35
        diag = horario([at(x0, 0, cap - dv), at(x0, dv, cap), at(x1, dv, cap), at(x1, 0, cap - dv)])
        diag = op([diag], [rc(0, 0, W, cap)], 'i')
        return diag + [rc(0, 0, v, cap, bl=c, br=c, tl=c, tr=c), rc(W - v, 0, W, cap, bl=c, br=c, tl=c, tr=c)]

    def Zhe(h=cap, d=dd, u=up):  # Ж: centre stem + the arms of K and their mirror
        K = C('K'); bK = bbox(K); xs = bK[0] + v
        arms = op(K, [rc(bK[0] - 5, -5, xs, cap + 5)], 'd')
        wh = cortes_h(arms, cap * 0.9); wh = wh[1] - wh[0]
        s = 0.8; a = wh * (1 - s) / 2
        arms = engordar_xy(escalar_xy(arms, s, 1, xs, 0), a, 0)
        armsR = mover(arms, -xs, 0)            # cut edge now at x = -a
        span = bbox(armsR)[2]
        cx = span + v / 2
        right = mover(armsR, cx + v / 2 - 1, 0)
        left = espelhar_h(right, cx)
        return [rc(cx - v / 2, 0, cx + v / 2, cap, bl=c, br=c, tl=c, tr=c)] + right + left

    def Che(h=cap, d=dd, u=up):  # Ч
        y0 = cap * 0.34
        return [horario([(0, cap - c), (c, cap), (v - c, cap), (v, cap - c), (v, y0 + t + r), (v + r, y0 + t),
                         (W - v / 2, y0 + t), (W - v / 2, y0), (Rc, y0), (0, y0 + Rc)]),
                rc(W - v, 0, W, cap, bl=c, br=c, tl=c, tr=c)]

    def caixa(x0, y0, x1, y1, RR=None, rr=None):
        RR = R if RR is None else RR; rr = r if rr is None else rr
        return [rc(x0, y0, x1, y1, RR, RR, RR, RR), furo(x0 + v, y0 + t, x1 - v, y1 - t, rr, rr, rr, rr)]

    def Yu(h=cap, d=dd, u=up):  # Ю
        gap = W * 0.2
        xo = v + gap; wo = wO * 0.86
        return ([rc(0, 0, v, cap, bl=c, br=c, tl=c, tr=c), rc(v / 2, barH[0], xo + v / 2, barH[1])]
                + caixa(xo, 0, xo + wo, cap))

    def Ef(h=cap, d=dd, u=up):  # Ф
        wf = W * 1.38
        return caixa(0, cap * 0.1, wf, cap * 0.9) + [rc(wf / 2 - v / 2, 0, wf / 2 + v / 2, cap, bl=c, br=c, tl=c, tr=c)]

    def Ya(h=cap, d=dd, u=up):  # Я
        Rr = C('R'); b = bbox(Rr)
        return espelhar_h(Rr, (b[0] + b[2]) / 2)

    def Ereverse(h=cap, d=dd, u=up):  # Э
        Cc = C('C'); b = bbox(Cc); m = (barH[0] + barH[1]) / 2
        return espelhar_h(Cc, (b[0] + b[2]) / 2) + [rc(b[0] + wC * 0.32, barH[0], b[2] - v / 2, barH[1], tl=c, bl=c)]

    def Ye(h=cap, d=dd, u=up):  # Є
        Cc = C('C'); b = bbox(Cc)
        return Cc + [rc(b[0] + v / 2, barH[0], b[0] + wC * 0.68, barH[1], tr=c, br=c)]

    def Ze(h=cap, d=dd, u=up):  # З = the digit 3
        return C('3')

    def U_(h=cap, d=dd, u=up):  # У: the lowercase y, standing on the baseline
        y = C('y'); b = bbox(y)
        return escalar_xy(mover(y, 0, -b[1]), 1, cap / (b[3] - b[1]))

    def arco(a, w1, h, ya):  # stem at a, h-shaped shoulder out to w1 (Ћ, Ђ)
        k = k_n
        return [horario([(a + v / 2, ya - k), (a + v, ya - k), (a + v + k, ya), (w1 - R, ya), (w1, ya - R),
                         (w1, c), (w1 - c, 0), (w1 - v + c, 0), (w1 - v, c), (w1 - v, ya - t - r),
                         (w1 - v - r, ya - t), (a + v + k, ya - t), (a + v, ya - t - k), (a + v / 2, ya - t - k)])]

    def Tshe(h=cap, d=dd, u=up):  # Ћ
        a = W * 0.26; w1 = a + W
        return [rc(0, cap - t, W * 0.92, cap, bl=c, tl=c, tr=c, br=c),
                rc(a, 0, a + v, cap, bl=c, br=c)] + arco(a, w1, cap, cap * 0.6)

    def gancho(xr, dprof, base=20, lw=None):  # leg going below the baseline and hooking left
        lw = v if lw is None else lw
        fw = lw + W * 0.3; y = -dprof
        return [horario([(xr - lw, base), (xr, base), (xr, y + Rc), (xr - Rc, y), (xr - fw + c, y), (xr - fw, y + c),
                         (xr - fw, y + t - c), (xr - fw + c, y + t), (xr - lw - r, y + t), (xr - lw, y + t + r)])]

    def Dje(h=cap, d=dd, u=up):  # Ђ
        a = W * 0.26; w1 = a + W
        return Tshe() + gancho(w1, d)

    # ---- accents taken from the Latin letters (after marks.py) ----
    def extra(com, sem):
        A, S_ = C(com), C(sem)
        conj = {tuple(round(v_ / 3) for v_ in bbox([c_])) for c_ in S_}
        return [c_ for c_ in A if tuple(round(v_ / 3) for v_ in bbox([c_])) not in conj]
    acc = {}
    for nome, com, sem in [('grave', 'È', 'E'), ('acute', 'Á', 'A'), ('dier', 'Ë', 'E'), ('breve', 'Ă', 'A'),
                           ('grave_l', 'è', 'e'), ('acute_l', 'á', 'a'), ('dier_l', 'ë', 'e'), ('breve_l', 'ă', 'a')]:
        a_ = extra(com, sem); b = bbox(a_)
        acc[nome] = mover(a_, -(b[0] + b[2]) / 2, 0)   # centred on x = 0, height kept

    def com_acento(cs, nome, cx=None):
        b = bbox(cs); cx = (b[0] + b[2]) / 2 if cx is None else cx
        return cs + mover(acc[nome], cx, 0)

    # small capitals
    def pequena(cs):
        xs = cortes_limpos(cs, t * 1.6)
        if not xs:  # diagonals across the middle: scale x and y apart, then square the cuts again
            cs = engordar_xy(escalar_xy(cs, sx, sy), ax, ay)
            return snap45(mover(cs, 0, ay), math.degrees(math.atan2(sy, sx)))
        # same scale both ways (angles kept), thicken back, then widen at x
        b = bbox(cs)
        dx = (b[2] - b[0] - v) * (sx - sy)
        def desloca(px): return px + dx * sum(px > x * sy for x in xs) / len(xs)
        cs = [[(desloca(px), py) for px, py in c_] for c_ in escalar_xy(cs, sy, sy)]
        cs = engordar_xy(cs, v * (1 - sy) / 2, ay)
        return mover(cs, 0, ay)

    # ---- table: code point, builder, (left, right) sidebearing ----
    capitais = {
        0x411: (Be, S, Bw), 0x413: (Ge, S, Er), 0x414: (De, S * 0.55, S * 0.55),
        0x416: (Zhe, Kd, Kd), 0x417: (Ze, lsb('3'), rsb('3')), 0x418: (I_, S, S),
        0x41B: (El, Kd * 1.6, S), 0x41F: (Pe, S, S), 0x423: (U_, lsb('Y'), rsb('Y')),
        0x424: (Ef, Rd, Rd), 0x426: (Tse, S, S * 0.55), 0x427: (Che, S, S), 0x428: (Sha, S, S),
        0x429: (Shcha, S, S * 0.55), 0x42A: (Hard, Tl, Bw), 0x42B: (Yeru, S, S), 0x42C: (Soft, S, Bw),
        0x42D: (Ereverse, Cr, Rd), 0x42E: (Yu, S, Rd), 0x42F: (Ya, Rl, S),
        0x402: (Dje, Tl, Rd * 0.8), 0x404: (Ye, Rd, Cr), 0x409: (Lje, Kd * 1.6, Bw), 0x40A: (Nje, S, Bw),
        0x40B: (Tshe, Tl, S), 0x40F: (Dzhe, S, S), 0x490: (Gup, S, Er),
    }
    feitos = {}
    for cp, (fn, l, rr) in capitais.items():
        feitos[cp] = (glifo(cp, fn(), l, rr), l, rr)
    for cp, ch in zip([0x410, 0x412, 0x415, 0x41A, 0x41C, 0x41D, 0x41E, 0x420, 0x421, 0x422, 0x425,
                       0x405, 0x406, 0x408, 0x400, 0x401, 0x407],
                      'АВЕКМНОРСТХ'.translate(str.maketrans('АВЕКМНОРСТХ', 'ABEKMHOPCTX')) + 'SIJÈËÏ'):
        alias(cp, ch)
    # capitals with accents
    for cp, base, a_ in [(0x403, 0x413, 'acute'), (0x40D, 0x418, 'grave'), (0x419, 0x418, 'breve'),
                         (0x40E, 0x423, 'breve')]:
        cs, l, rr = feitos[base]
        glifo(cp, com_acento([list(c_) for c_ in cs], a_), l, rr)
    Kc = C('K')
    glifo(0x40C, com_acento(Kc, 'acute', (bbox(Kc)[0] + bbox(Kc)[2]) / 2 - 0), lsb('K'), rsb('K'))

    # ---- lowercase ----
    for cp, ch in zip([0x430, 0x435, 0x43E, 0x440, 0x441, 0x443, 0x445, 0x455, 0x456, 0x458,
                       0x450, 0x451, 0x457, 0x45B],
                      'aeopcyxsijèëïħ'):
        alias(cp, ch)
    # builders that need the descender / upturn told in advance (they get scaled)
    pequenas = {
        0x432: ('B', S, Bw), 0x433: (Ge, S, Er), 0x434: (De, S * 0.55, S * 0.55), 0x436: (Zhe, Kd, Kd),
        0x437: (Ze, lsb('3'), rsb('3')), 0x438: (I_, S, S), 0x43A: ('K', S, Kd),
        0x43C: ('M', lsb('M'), rsb('M')), 0x43D: ('H', S, S), 0x43F: (Pe, S, S), 0x442: ('T', Tl, Tl),
        0x446: (Tse, S, S * 0.55), 0x447: (Che, S, S), 0x448: (Sha, S, S), 0x449: (Shcha, S, S * 0.55),
        0x44A: (Hard, Tl, Bw), 0x44B: (Yeru, S, S), 0x44C: (Soft, S, Bw), 0x44D: (Ereverse, Cr, Rd),
        0x44E: (Yu, S, Rd), 0x44F: (Ya, Rl, S), 0x454: (Ye, Rd, Cr),
        0x45A: (Nje, S, Bw), 0x45F: (Dzhe, S, S), 0x491: (Gup, S, Er),
    }
    feitos_l = {}
    for cp, (fn, l, rr) in pequenas.items():
        cs = C(fn) if isinstance(fn, str) else fn(cap, dd_l / sy, up_l / sy)
        cs = pequena(cs)
        feitos_l[cp] = (glifo(cp, cs, l * fl, rr * fl), l * fl, rr * fl)
    aLl = aL * sx; wn = ink('n')
    feitos_l[0x43B] = (glifo(0x43B, El(xh, a=aLl, w=aLl + wn), Kd * 1.6 * fl, S * fl), Kd * 1.6 * fl, S * fl)
    wl = aLl + wn * 0.86
    feitos_l[0x459] = (glifo(0x459, El(xh, a=aLl, w=wl) + mover(pequena(soft), wl - v, 0), Kd * 1.6 * fl, Bw * fl),
                       Kd * 1.6 * fl, Bw * fl)
    for cp, base, a_ in [(0x453, 0x433, 'acute_l'), (0x45C, 0x43A, 'acute_l'), (0x45D, 0x438, 'grave_l'),
                         (0x439, 0x438, 'breve_l')]:
        cs, l, rr = feitos_l[base]
        glifo(cp, com_acento([list(c_) for c_ in cs], a_), l, rr)
    y = C('y'); by = bbox(y)
    glifo(0x45E, com_acento(y, 'breve_l', (by[0] + by[2]) / 2), lsb('y'), rsb('y'))
    # б: the bowl of o with a stem rising to the ascender and a flag
    o = C('o'); bo = bbox(o); Ro = canto(max(o, key=lambda c_: abs(area(c_))))
    glifo(0x431, o + [rc(bo[0], xh / 2, bo[0] + v, asc, tl=Ro, bl=c),
                      rc(bo[0], asc - t, bo[2] - v * 0.2, asc, tl=Ro, tr=c, br=c)], lsb('o'), rsb('o'))
    # ф: a wide bowl with a stem from the descender to the ascender
    wf = (bo[2] - bo[0]) * 1.36
    ro = canto(min(o, key=lambda c_: abs(area(c_))))
    glifo(0x444, [rc(0, 0, wf, xh, Ro, Ro, Ro, Ro), furo(v, t, wf - v, xh - t, ro, ro, ro, ro),
                  rc(wf / 2 - v / 2, desc, wf / 2 + v / 2, asc, bl=c, br=c, tl=c, tr=c)], lsb('o'), rsb('o'))
    # ђ: ħ whose right leg hooks below the baseline
    hb = C('ħ'); bh = bbox(hb)
    glifo(0x452, hb + gancho(bh[2], dd_l), lsb('ħ'), rsb('o'))


    # ================= Cyrillic Extended (U+0460–04FF) =================
    for nome, com, sem in [('macron', 'Ā', 'A'), ('dacute', 'Ő', 'O'), ('caron', 'Č', 'C'),
                           ('macron_l', 'ā', 'a'), ('dacute_l', 'ő', 'o'), ('caron_l', 'č', 'c')]:
        a_ = extra(com, sem); b = bbox(a_)
        acc[nome] = mover(a_, -(b[0] + b[2]) / 2, 0)
    for k_ in ('', '_l'):
        g_ = acc['grave' + k_]; gb = bbox(g_); gw = gb[2] - gb[0]
        acc['dgrave' + k_] = mover(g_, -gw * 0.62, 0) + mover(g_, gw * 0.62, 0)
        base_y = bbox(acc['acute' + k_])[1]
        tw_, tt = W * 0.5, t * 0.8          # titlo: a bar with its ends turned down
        acc['titlo' + k_] = [rc(-tw_ / 2, base_y + tt, tw_ / 2, base_y + 2 * tt, tl=c, tr=c),
                             rc(-tw_ / 2, base_y, -tw_ / 2 + tt, base_y + 2 * tt, bl=c),
                             rc(tw_ / 2 - tt, base_y, tw_ / 2, base_y + 2 * tt, br=c)]

    def norm(cs):
        b = bbox(cs); return mover([list(c_) for c_ in cs], -b[0], 0)

    Kn, Xn, Hn, Mn, Cn, Tn, Yn, An, Vn, On = (norm(C(ch)) for ch in 'KXHMCTYAVO')
    wK, wX, wM, wT, wY, wA, wV = (bbox(g_)[2] for g_ in (Kn, Xn, Mn, Tn, Yn, An, Vn))
    ym = (barH[0] + barH[1]) / 2

    # descenders
    def cauda(xr, d, ponta=False):  # Ц-style, right of a stem that ends at xr ("with tail": pointed)
        return [rc(xr - v, 0, xr + v, t, bl=c, br=c), rc(xr, -d, xr + v, t, bl=(v if ponta else c), br=(0 if ponta else c))]

    def cauda_esq(xl, d):  # left of a stem that starts at xl (Ӌ)
        return [rc(xl - v, 0, xl + v, t, bl=c, br=c), rc(xl - v, -d, xl, t, bl=c, br=c)]

    def pe(cs):  # flat bottom of the right foot
        pes = [(min(p[0], q[0]), max(p[0], q[0])) for c_ in uniao(cs) for p, q in zip(c_, c_[1:] + c_[:1])
               if abs(p[1]) < 0.6 and abs(q[1]) < 0.6]
        return max(pes, key=lambda e: e[1])

    def sob_pe(cs, d):  # under the flat bottom of the right foot (Қ Җ Ҳ)
        xa, xb = pe(cs)
        return [rc(xa, -d, xb, 0.5, bl=c, br=c)]

    def gancho_pe(cs, d):  # hook under the right foot (Ӽ)
        xa, xb = pe(cs)
        return gancho(xb, d, base=0.5, lw=xb - xa)

    def sob_meio(cs, d):  # under the middle of the bottom bar (Ҙ Ҫ Ҿ)
        b = bbox(cs); cx = (b[0] + b[2]) / 2
        return [rc(cx - v / 2, -d, cx + v / 2, t * 0.6, bl=c, br=c)]

    def gancho_dir(xl, d):  # hook to the right under a stem that starts at xl
        return espelhar_h(gancho(xl + v, d), xl + v / 2)

    def iot(cs, ybar):  # iotified letters: І joined by a bar to the letter
        b = bbox(cs); xo = v + W * 0.2
        cs = mover([list(c_) for c_ in cs], xo - b[0], 0)
        xin = min(cortes_h(cs, ybar)) + v * 0.5
        return [rc(0, 0, v, cap, bl=c, br=c, tl=c, tr=c), rc(v / 2, ybar - t / 2, xin, ybar + t / 2)] + cs

    def e_cap():  # a capital "e": C closed by a bar
        return Cn + [rc(v / 2, ym - t / 2, wC - v / 2, ym + t / 2), rc(wC - v, ym - t / 2, wC, cap * 0.72)]

    def omega(meio=0.62):  # Ѡ: three stems on a rounded base, the middle one short
        w = W * 1.42; cx = w / 2
        out = [rc(0, 0, w, cap, bl=R, br=R, tl=c, tr=c)]
        out = op(out, [rc(v, t, cx - v / 2, cap + 5, bl=r), rc(cx + v / 2, t, w - v, cap + 5, br=r),
                       rc(cx - v / 2 - 1, cap * meio, cx + v / 2 + 1, cap + 5)], 'd')
        return out

    def te(cx, y0, y1, w):  # a small т standing on y0
        return [rc(cx - w / 2, y1 - t, cx + w / 2, y1, bl=c, br=c, tl=c, tr=c), rc(cx - v / 2, y0, cx + v / 2, y1, bl=c, br=c)]

    xs0 = cortes_h(An, 1); whA = xs0[1] - xs0[0]; inA = xs0[2] - xs0[1]
    precisa = v + 2 * max(v * 0.75, W * 0.12)          # stem plus a clear gap each side
    sA = max(1.0, (precisa - whA) / max(inA - whA, 1) if inA < precisa else 1.0)
    AnL = norm(engordar_xy(escalar_xy(An, sA, 1), whA * (sA - 1) / 2, 0)) if sA > 1 else An
    wAL = bbox(AnL)[2]
    def yus_m(h=cap, d=dd, u=up):  # Ѧ
        cx = wAL / 2; yb = cortes_v(AnL, cx)[0]
        return AnL + [rc(cx - v / 2, 0, cx + v / 2, yb + 2, bl=c, br=c)]

    wYb = W * 1.1 + v * 1.6
    yYb = cap * 0.44

    def corta(p, q, w, caixa):  # stroke p→q run on past both ends, then cut by the box
        dx_, dy_ = q[0] - p[0], q[1] - p[1]; l_ = math.hypot(dx_, dy_); e = w * 2
        p = (p[0] - dx_ / l_ * e, p[1] - dy_ / l_ * e); q = (q[0] + dx_ / l_ * e, q[1] + dy_ / l_ * e)
        return op(polilinha([p, q], w), [rc(*caixa)], 'i')

    def yus_b(h=cap, d=dd, u=up):  # Ѫ: a ▽ standing on a bar, centre stem and splayed legs
        w = wYb; cx = w / 2; yb0, yb1 = yYb - t / 2, yYb + t / 2
        ext = horario([(0, cap), (w, cap), (cx, yb0)])
        # the counter: top edge t down, slanted edges v in (lines offset inwards)
        def off(p, q, d_):
            dx_, dy_ = q[0] - p[0], q[1] - p[1]; l_ = math.hypot(dx_, dy_)
            nx, ny = dy_ / l_, -dx_ / l_          # inward for this clockwise triangle
            return (p[0] + nx * d_, p[1] + ny * d_), (q[0] + nx * d_, q[1] + ny * d_)
        def cruza(a, b):
            (x1, y1), (x2, y2) = a; (x3, y3), (x4, y4) = b
            den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
            tt = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
            return (x1 + tt * (x2 - x1), y1 + tt * (y2 - y1))
        topo = ((0, cap - t), (w, cap - t))
        esq = off((cx, yb0), (0, cap), v * 1.05); dir_ = off((w, cap), (cx, yb0), v * 1.05)
        a, b, ap = cruza(topo, esq), cruza(topo, dir_), cruza(esq, dir_)
        cs = [ext]
        if ap[1] < cap - t - v * 0.5:
            furo_ = op([horario([a, b, ap])], [rc(-10, yb1, w + 10, cap)], 'i')
            cs = op(cs, furo_, 'd')
        pernas = (corta((cx - v * 1.7, yb0), (v * 0.6, 0), v * 1.05, (0, 0, cx, yb0 + 1))
                  + corta((cx + v * 1.7, yb0), (w - v * 0.6, 0), v * 1.05, (cx, 0, w, yb0 + 1)))
        return cs + [rc(0, yb0, w, yb1, bl=c, br=c), rc(cx - v / 2, 0, cx + v / 2, yb0 + 1, bl=c, br=c)] + pernas

    def dze(h=cap, d=dd, u=up):  # Ӡ: flat top, diagonal, a clean lower bowl
        three = norm(C('3')); w3 = bbox(three)[2]; ys = cortes_v(three, w3 * 0.6)
        topo_bar = ys[3]
        xb = min(x for c_ in three for x, y_ in c_ if topo_bar - t < y_ < topo_bar and x > v)  # left end of 3's middle bar
        y_term = cortes_v(three, v / 2)[1]                                                    # top of 3's lower-left end
        baixo = op([rc(0, 0, w3, topo_bar, bl=R, br=R, tr=R)],
                   [rc(v, t, w3 - v, topo_bar - t, r, r, r, 0), rc(-1, y_term, w3 - v, topo_bar - t),
                    rc(-1, topo_bar - t - 1, xb, topo_bar + 1)], 'd')
        p0, p1 = (w3 - v * 0.55, cap - t), (xb + v * 0.2, topo_bar - t / 2)
        diag = corta(p0, p1, v * 1.1, (-10, topo_bar - t, w3, cap - t / 2))
        return baixo + diag + [rc(v * 0.2, cap - t, w3, cap, tl=c, tr=c, bl=c)]

    def ka_gancho(h=cap, d=dd, u=up):  # Ӄ: stem, the upper arm of K, a shoulder that hooks under
        xs = bK0 = 0
        a1 = cortes_h(Kn, cap * 0.95)[-2:]; a2 = cortes_h(Kn, cap * 0.62)[-2:]
        def lin(i, y_):  # edge i of the arm at height y_
            return a2[i] + (a1[i] - a2[i]) * (y_ - cap * 0.62) / (cap * 0.33)
        ya = cap * 0.44
        arm = horario([(lin(0, ya - t), ya - t), (lin(0, cap), cap), (lin(1, cap), cap), (lin(1, ya - t), ya - t)])
        arm = op([arm], [rc(v / 2, ya - t, wK + 50, cap)], 'i')
        w1 = W * 0.98
        return [rc(0, 0, v, cap, bl=c, br=c, tl=c, tr=c)] + arm + arco(0, w1, cap, ya) + gancho(w1, d)

    def ge_traco(h=cap, d=dd, u=up):  # Ғ
        f_ = W * 0.18
        return mover(Ge(), f_, 0) + [rc(0, ym - t / 2, f_ + v + W * 0.32, ym + t / 2, tl=c, bl=c, tr=c, br=c)]

    def soft_cruz(longa):  # Ѣ (long bar) and Ҍ (short bar)
        f_ = W * (0.3 if longa else 0.2); yb_ = cap * 0.8
        return mover(soft, f_, 0) + [rc(0, yb_ - t / 2, f_ + v + (W * 0.32 if longa else f_), yb_ + t / 2, bl=c, tl=c, tr=c, br=c)]

    def soft_cruz_l(longa):  # ѣ ҍ: the stem rises to the ascender, the bar crosses it
        f_ = W * (0.3 if longa else 0.2) * sx; yb_ = (xh + asc) / 2
        b_ = pequena(soft)
        return (mover(b_, f_ - bbox(b_)[0], 0) + [rc(f_, xh - t, f_ + v, asc, tl=c, tr=c),
                rc(0, yb_ - t / 2, f_ + v + (wn * 0.3 if longa else f_), yb_ + t / 2, bl=c, tl=c, tr=c, br=c)])

    def tick(cs, yb_, Rk):  # Ҏ ҏ: a short 45° stroke across the bowl's lower right corner cut
        w_ = bbox(cs)[2]; mx, my = w_ - Rk / 2, yb_ + Rk / 2      # middle of the cut
        dentro, fora = (v + r) * 0.75, v * 0.75
        k_ = 1 / math.sqrt(2)
        return cs + polilinha([(mx - dentro * k_, my + dentro * k_), (mx + fora * k_, my - fora * k_)], v * 0.7)

    def er_tick():
        Pn = norm(C('P')); return tick(Pn, cortes_v(Pn, bbox(Pn)[2] * 0.6)[0], R)

    ext_caps = {
        # code point: (builder, left, right, accent)
        0x460: (lambda h=cap, d=dd, u=up: omega(), S, S, None),
        0x462: (lambda h=cap, d=dd, u=up: soft_cruz(True), Tl, Bw, None),
        0x464: (lambda h=cap, d=dd, u=up: iot(Ye(), ym), S, Cr, None),
        0x466: (yus_m, lsb('A'), rsb('A'), None),
        0x468: (lambda h=cap, d=dd, u=up: iot(yus_m(), cortes_v(AnL, wAL / 2)[0] + t / 2), S, rsb('A'), None),
        0x46A: (yus_b, Kd, Kd, None),
        0x46C: (lambda h=cap, d=dd, u=up: iot(yus_b(), yYb), S, Kd, None),
        0x46E: (lambda h=cap, d=dd, u=up: Ze() + sob_meio(Ze(), d), lsb('3'), rsb('3'), 'caron'),
        0x470: (lambda h=cap, d=dd, u=up: norm(contornos(gs, cmap[0x3A8])), S * 0.6, S * 0.6, None),
        0x472: (lambda h=cap, d=dd, u=up: norm(contornos(gs, cmap[0x398])), Rd, Rd, None),
        0x474: (lambda h=cap, d=dd, u=up: Vn + [rc(wV - v * 0.9, cap - t, wV + W * 0.16, cap, tr=c, br=c)], lsb('V'), Er, None),
        0x476: (lambda h=cap, d=dd, u=up: Vn + [rc(wV - v * 0.9, cap - t, wV + W * 0.16, cap, tr=c, br=c)], lsb('V'), Er, 'dgrave'),
        0x478: (lambda h=cap, d=dd, u=up: On + mover(norm(C('y')), wO + lsb('y') + Rd * 0.6, 0), Rd, rsb('y'), None),
        0x47A: (lambda h=cap, d=dd, u=up: On + [rc(wO / 2 - v * 0.4, cap - t - cap * 0.1, wO / 2 + v * 0.4, cap - t + 1, bl=c, br=c)], Rd, Rd, None),
        0x47C: (lambda h=cap, d=dd, u=up: omega(), S, S, 'titlo'),
        0x47E: (lambda h=cap, d=dd, u=up: omega(0.48) + te(W * 0.71, cap * 0.62, cap * 1.14, min(W * 0.45, W * 1.42 - 2 * v - W * 0.24)), S, S, None),
        0x480: (lambda h=cap, d=dd, u=up: Cn + [rc(0, -d, v, cap * 0.35, bl=c, br=c)], Rd, Cr, None),
        0x48A: (lambda h=cap, d=dd, u=up: I_() + cauda(W, d, True), S, S * 0.55, 'breve'),
        0x48C: (lambda h=cap, d=dd, u=up: soft_cruz(False), Tl, Bw, None),
        0x48E: (lambda h=cap, d=dd, u=up: er_tick(), S, Rl, None),
        0x492: (ge_traco, Tl, Er, None),
        0x494: (lambda h=cap, d=dd, u=up: Ge() + arco(0, W, cap, cap * 0.52) + gancho(W, d), S, Rd * 0.8, None),
        0x496: (lambda h=cap, d=dd, u=up: Zhe() + sob_pe(Zhe(), d), Kd, Kd, None),
        0x498: (lambda h=cap, d=dd, u=up: Ze() + sob_meio(Ze(), d), lsb('3'), rsb('3'), None),
        0x49A: (lambda h=cap, d=dd, u=up: Kn + sob_pe(Kn, d), S, Kd, None),
        0x49C: (lambda h=cap, d=dd, u=up: Kn + [rc(sum(cortes_h(Kn, cap * 0.7)[-2:]) / 2 - v * 0.375, cap * 0.5,
                                                     sum(cortes_h(Kn, cap * 0.7)[-2:]) / 2 + v * 0.375, cap * 0.9, bl=c, br=c, tl=c, tr=c)], S, Kd, None),
        0x49E: (lambda h=cap, d=dd, u=up: mover(Kn, W * 0.18, 0) + [rc(0, cap * 0.8 - t / 2, W * 0.36 + v, cap * 0.8 + t / 2, bl=c, tl=c, tr=c, br=c)], Tl, Kd, None),
        0x4A0: (lambda h=cap, d=dd, u=up: mover(Kn, W * 0.3, 0) + [rc(0, cap - t, W * 0.3 + v, cap, bl=c, tl=c)], Tl, Kd, None),
        0x4A2: (lambda h=cap, d=dd, u=up: Hn + cauda(W, d), S, S * 0.55, None),
        0x4A4: (lambda h=cap, d=dd, u=up: Hn + [rc(W - v, cap - t, W + W * 0.45, cap, tr=c, br=c)], S, Er, None),
        0x4A6: (lambda h=cap, d=dd, u=up: Pe() + arco(W - v, W - v + max(W * 0.72, 2 * v + W * 0.4), cap, cap * 0.5)
                + gancho(W - v + max(W * 0.72, 2 * v + W * 0.4), d), S, Rd * 0.8, None),
        0x4A8: (lambda h=cap, d=dd, u=up: On + [rc(wO - v, -d, wO, R, bl=c, br=c)], Rd, Rd, None),
        0x4AA: (lambda h=cap, d=dd, u=up: Cn + sob_meio(Cn, d), Rd, Cr, None),
        0x4AC: (lambda h=cap, d=dd, u=up: Tn + cauda(wT / 2 + v / 2, d), Tl, Tl, None),
        0x4B0: (lambda h=cap, d=dd, u=up: Yn + [rc(wY / 2 - W * 0.3, cap * 0.3 - t / 2, wY / 2 + W * 0.3, cap * 0.3 + t / 2, bl=c, tl=c, tr=c, br=c)], lsb('Y'), rsb('Y'), None),
        0x4B2: (lambda h=cap, d=dd, u=up: Xn + sob_pe(Xn, d), lsb('X'), rsb('X'), None),
        0x4B4: (lambda h=cap, d=dd, u=up: [rc(0, cap - t, W * 0.32 + v, cap, tl=c, bl=c)] + mover(Tse(d=d), W * 0.32, 0), Tl, S * 0.55, None),
        0x4B6: (lambda h=cap, d=dd, u=up: Che() + cauda(W, d), S, S * 0.55, None),
        0x4B8: (lambda h=cap, d=dd, u=up: Che() + [rc(W / 2 - v * 0.375, cap * 0.34 - t * 0.7, W / 2 + v * 0.375, cap * 0.34 + t * 2.4, bl=c, br=c, tl=c, tr=c)], S, S, None),
        0x4BA: (lambda h=cap, d=dd, u=up: [rc(0, 0, v, cap, bl=c, br=c, tl=c, tr=c)] + arco(0, W, cap, cap * 0.6), S, S, None),
        0x4BC: (lambda h=cap, d=dd, u=up: mover(e_cap(), W * 0.2, 0) + [rc(0, ym - t / 2, W * 0.2 + v, ym + t / 2, bl=c, tl=c)], Tl, Cr, None),
        0x4BE: (lambda h=cap, d=dd, u=up: mover(e_cap(), W * 0.2, 0) + [rc(0, ym - t / 2, W * 0.2 + v, ym + t / 2, bl=c, tl=c)] + sob_meio(mover(Cn, W * 0.2, 0), d), Tl, Cr, None),
        0x4C1: (Zhe, Kd, Kd, 'breve'),
        0x4C3: (ka_gancho, S, Rd * 0.8, None),
        0x4C5: (lambda h=cap, d=dd, u=up: El() + cauda(aL + W, d, True), Kd * 1.6, S * 0.55, None),
        0x4C7: (lambda h=cap, d=dd, u=up: Hn + gancho(W, d), S, S, None),
        0x4C9: (lambda h=cap, d=dd, u=up: Hn + cauda(W, d, True), S, S * 0.55, None),
        0x4CB: (lambda h=cap, d=dd, u=up: Che() + cauda_esq(W - v, d), S, S, None),
        0x4CD: (lambda h=cap, d=dd, u=up: Mn + cauda(wM, d, True), lsb('M'), S * 0.55, None),
        0x4D8: (lambda h=cap, d=dd, u=up: girar(e_cap(), 180, wC / 2, cap / 2), Cr, Rd, None),
        0x4DA: (lambda h=cap, d=dd, u=up: girar(e_cap(), 180, wC / 2, cap / 2), Cr, Rd, 'dier'),
        0x4DC: (Zhe, Kd, Kd, 'dier'),
        0x4DE: (Ze, lsb('3'), rsb('3'), 'dier'),
        0x4E0: (dze, lsb('3'), rsb('3'), None),
        0x4E2: (I_, S, S, 'macron'),
        0x4E4: (I_, S, S, 'dier'),
        0x4E8: (lambda h=cap, d=dd, u=up: On + [rc(v / 2, ym - t / 2, wO - v / 2, ym + t / 2)], Rd, Rd, None),
        0x4EA: (lambda h=cap, d=dd, u=up: On + [rc(v / 2, ym - t / 2, wO - v / 2, ym + t / 2)], Rd, Rd, 'dier'),
        0x4EC: (Ereverse, Cr, Rd, 'dier'),
        0x4EE: (U_, lsb('Y'), rsb('Y'), 'macron'),
        0x4F0: (U_, lsb('Y'), rsb('Y'), 'dier'),
        0x4F2: (U_, lsb('Y'), rsb('Y'), 'dacute'),
        0x4F4: (Che, S, S, 'dier'),
        0x4F6: (lambda h=cap, d=dd, u=up: Ge() + cauda(v, d), S, Er, None),
        0x4F8: (Yeru, S, S, 'dier'),
        0x4FA: (lambda h=cap, d=dd, u=up: ge_traco() + gancho_dir(W * 0.18, d), Tl, Er, None),
        0x4FC: (lambda h=cap, d=dd, u=up: Xn + gancho_pe(Xn, d), lsb('X'), rsb('X'), None),
        0x4FE: (lambda h=cap, d=dd, u=up: Xn + [rc(wX * 0.16, cap / 2 - t / 2, wX * 0.84, cap / 2 + t / 2, bl=c, tl=c, tr=c, br=c)], lsb('X'), rsb('X'), None),
    }
    for cp, (fn, l, rr, a_) in ext_caps.items():
        cs = fn()
        if a_: cs = com_acento(uniao(cs), a_)
        glifo(cp, cs, l, rr)
    # lowercase: the same builders as small capitals (accents from the lowercase)
    proprias = {0x473, 0x475, 0x477, 0x479, 0x47B, 0x481, 0x48F, 0x4A9, 0x4AB, 0x4AF, 0x4B1, 0x4B3, 0x4BD, 0x4BF,
                0x4D9, 0x4DB, 0x4E1, 0x4E9, 0x4EB, 0x4EF, 0x4F1, 0x4F3, 0x4FD, 0x4FF, 0x463, 0x48D, 0x471}
    for cp, (fn, l, rr, a_) in ext_caps.items():
        if cp + 1 in proprias: continue
        cs = pequena(fn(cap, dd_l / sy, up_l / sy))
        if a_: cs = com_acento(uniao(cs), a_ + '_l')
        glifo(cp + 1, cs, l * fl, rr * fl)
    # lowercase drawn from the Latin lowercase
    on, xn, cn, en, pn_, vn, yn = (norm(C(ch)) for ch in 'oxcepvy')
    wo_, wx_, wc_, we_, wp_, wv_, wy_ = (bbox(g_)[2] for g_ in (on, xn, cn, en, pn_, vn, yn))
    lo, ro_ = lsb('o'), rsb('o')
    ye_l = C('e'); be_ = bbox(ye_l); yme = (cortes_v(en, we_ / 2)[1] + cortes_v(en, we_ / 2)[2]) / 2 if len(cortes_v(en, we_ / 2)) >= 4 else xh / 2
    def barra_o(curta):  # ө: bar across; ѳ: short bar clear of the sides (as in Θ)
        ins = v + (wo_ - 2 * v) * 0.2 if curta else v / 2
        return [rc(ins, xh / 2 - t / 2, wo_ - ins, xh / 2 + t / 2, *((c,) * 4 if curta else ()))]
    psi = norm(contornos(gs, cmap[0x3C8]))
    novos_l = {
        0x463: (soft_cruz_l(True), Tl * fl, Bw * fl, None),
        0x48D: (soft_cruz_l(False), Tl * fl, Bw * fl, None),
        0x471: (psi, lsb('u'), rsb('u'), None),
        0x473: (on + barra_o(True), lo, ro_, None),
        0x475: (vn + [rc(wv_ - v * 0.9, xh - t, wv_ + wn * 0.16, xh, tr=c, br=c)], lsb('v'), Er * fl, None),
        0x477: (vn + [rc(wv_ - v * 0.9, xh - t, wv_ + wn * 0.16, xh, tr=c, br=c)], lsb('v'), Er * fl, 'dgrave_l'),
        0x479: (on + mover(yn, wo_ + lsb('y') + ro_ * 0.6, 0), lo, rsb('y'), None),
        0x47B: (on + [rc(wo_ / 2 - v * 0.4, xh - t - xh * 0.1, wo_ / 2 + v * 0.4, xh - t + 1, bl=c, br=c)], lo, ro_, None),
        0x481: (cn + [rc(0, -dd_l, v, xh * 0.35, bl=c, br=c)], lo, rsb('c'), None),
        0x48F: (tick(pn_, 0, Ro), lsb('p'), Rl * fl, None),
        0x4A9: (on + [rc(wo_ - v, -dd_l, wo_, Ro, bl=c, br=c)], lo, ro_, None),
        0x4AB: (cn + sob_meio(cn, dd_l), lo, rsb('c'), None),
        0x4AF: (engordar_xy(escalar_xy(mover(Yn, 0, 0), sx, (xh - desc) / cap), ax, 0), lsb('Y') * fl, rsb('Y') * fl, 'desce'),
        0x4B1: (None, lsb('Y') * fl, rsb('Y') * fl, 'desce_barra'),
        0x4B3: (xn + sob_pe(xn, dd_l), lsb('x'), rsb('x'), None),
        0x4BD: (mover(en, wn * 0.2, 0) + [rc(0, yme - t / 2, wn * 0.2 + v, yme + t / 2, bl=c, tl=c)], Tl * fl, rsb('e'), None),
        0x4BF: (mover(en, wn * 0.2, 0) + [rc(0, yme - t / 2, wn * 0.2 + v, yme + t / 2, bl=c, tl=c)] + sob_meio(mover(en, wn * 0.2, 0), dd_l), Tl * fl, rsb('e'), None),
        0x4D9: (girar(en, 180, we_ / 2, xh / 2), rsb('e'), lsb('e'), None),
        0x4DB: (girar(en, 180, we_ / 2, xh / 2), rsb('e'), lsb('e'), 'dier_l'),
        0x4E1: (None, lsb('3') * fl, rsb('3') * fl, 'dze'),
        0x4E9: (on + barra_o(False), lo, ro_, None),
        0x4EB: (on + barra_o(False), lo, ro_, 'dier_l'),
        0x4EF: (yn, lsb('y'), rsb('y'), 'macron_l'),
        0x4F1: (yn, lsb('y'), rsb('y'), 'dier_l'),
        0x4F3: (yn, lsb('y'), rsb('y'), 'dacute_l'),
        0x4FD: (xn + gancho_pe(xn, dd_l), lsb('x'), rsb('x'), None),
        0x4FF: (xn + [rc(wx_ * 0.16, xh / 2 - t / 2, wx_ * 0.84, xh / 2 + t / 2, bl=c, tl=c, tr=c, br=c)], lsb('x'), rsb('x'), None),
    }
    for cp, (cs, l, rr, a_) in novos_l.items():
        if a_ == 'desce' or a_ == 'desce_barra':   # ү ұ: the capital Y hanging from the x-height
            cs = mover(engordar_xy(escalar_xy(Yn, sx, (xh - desc) / cap), ax, 0), 0, desc)
            if a_ == 'desce_barra':
                b_ = bbox(cs); cx_ = (b_[0] + b_[2]) / 2
                cs = cs + [rc(cx_ - wn * 0.28, -t * 0.2 - t / 2, cx_ + wn * 0.28, -t * 0.2 + t / 2, bl=c, tl=c, tr=c, br=c)]
            a_ = None
        if a_ == 'dze':   # ӡ: the capital, narrower, hanging below the baseline
            cs = mover(engordar_xy(escalar_xy(dze(), sx, (xh - desc) / cap), ax, 0), 0, desc); a_ = None
        if a_: cs = com_acento(uniao(cs), a_)
        glifo(cp, cs, l, rr)
    for cp, ch in [(0x4AE, 'Y'), (0x4BB, 'h'), (0x4C0, 'I'), (0x4CF, 'l'), (0x4D0, 'Ă'), (0x4D1, 'ă'),
                   (0x4D2, 'Ä'), (0x4D3, 'ä'), (0x4D4, 'Æ'), (0x4D5, 'æ'), (0x4D6, 'Ĕ'), (0x4D7, 'ĕ'),
                   (0x4E6, 'Ö'), (0x4E7, 'ö')]:
        alias(cp, ch)
    # ҂ thousands sign
    sl = polilinha([(0, -cap * 0.12), (cap * 0.62, cap * 0.5)], v)
    tk = cap * 0.13
    glifo(0x482, sl + polilinha([(cap * 0.12 - tk, cap * 0.0 + tk), (cap * 0.12 + tk, cap * 0.0 - tk)], v * 0.9)
          + polilinha([(cap * 0.3 - tk, cap * 0.18 + tk), (cap * 0.3 + tk, cap * 0.18 - tk)], v * 0.9), S * 0.6, S * 0.6)
    # combining marks (no advance; drawn over the letter before them)
    cxm = -(adv('n')) / 2
    ay_l = bbox(acc['acute_l'])[1]
    def marca(cp, cs):
        cs = uniao(cs); nome = f'uni{cp:04X}'
        novos[nome] = (cs, 0); mapa[cp] = nome
    marca(0x483, mover(acc['titlo_l'], cxm, 0))
    s_ = t * 0.85
    marca(0x484, polilinha([(cxm - s_ * 1.4, ay_l + s_ * 0.5), (cxm, ay_l + s_ * 0.5), (cxm + s_ * 1.2, ay_l + s_ * 1.7)], s_))
    q_ = [list(c_) for c_ in contornos(gs, cmap[0x2018])]; bq = bbox(q_)
    marca(0x485, mover(q_, cxm - (bq[0] + bq[2]) / 2, ay_l - bq[1]))
    q_ = [list(c_) for c_ in contornos(gs, cmap[0x2019])]; bq = bbox(q_)
    marca(0x486, mover(q_, cxm - (bq[0] + bq[2]) / 2, ay_l - bq[1]))
    br_ = acc['breve_l']; bb_ = bbox(br_)
    marca(0x487, mover(flip_v(br_, (bb_[1] + bb_[3]) / 2), cxm, 0))
    rr_ = cap * 0.62; cy_ = xh / 2
    pontos = []; raios = []
    for i in range(8):
        a = math.radians(90 + 45 * i); px, py = cxm + rr_ * math.cos(a), cy_ + rr_ * math.sin(a)
        pontos.append(rc(px - t * 0.55, py - t * 0.55, px + t * 0.55, py + t * 0.55))
        raios += polilinha([(cxm + (rr_ - t) * math.cos(a), cy_ + (rr_ - t) * math.sin(a)),
                            (cxm + (rr_ + t * 0.9) * math.cos(a), cy_ + (rr_ + t * 0.9) * math.sin(a))], t * 0.9)
    marca(0x488, pontos)
    marca(0x489, raios)


    # ================= Cyrillic Supplement (U+0500–052F) =================
    def gancho_u(xs, hh=None, L=None):  # foot to the right of a stem ending at xs, turning up (Komi letters)
        L = max(W * 0.36, v * 2.3) if L is None else L; hh = cap * 0.32 if hh is None else hh
        k = min(Rc, t * 0.9, v * 0.9); xe = xs + L
        return [rc(xs - v, 0, xe, t, bl=c, br=k), rc(xe - v, 0, xe, hh, br=k, tl=c, tr=c),
                horario([(xe - v, t), (xe - v - r, t), (xe - v, t + r)])]

    def dfeet(x0, x1, d):  # Д's base: a bar with a foot under each end
        return [rc(x0, 0, x1, t, bl=c, br=c), rc(x0, -d, x0 + v, t, bl=c, br=c), rc(x1 - v, -d, x1, t, bl=c, br=c)]

    soft_esp = norm(espelhar_h(soft, wSoft / 2))          # Ь turned around: Komi De
    En_ = norm(C('E')); barrasE = op(En_, [rc(-1, -1, v + 0.5, cap + 1)], 'd')
    Pn_ = norm(C('P')); wP_ = bbox(Pn_)[2]; ybP = cortes_v(Pn_, wP_ * 0.6)[0]
    wYa = bbox(norm(Ya()))[2]
    w3_ = bbox(norm(C('3')))[2]
    zx = cortes_h(Ze(), cap * 0.2)[-2:]                  # right side of З's lower bowl (same frame as Ze())
    cx_ = cortes_h(Cn, cap * 0.25)[-2:]                  # C's lower terminal
    wL_ = aL + W
    def lha():
        wl = aL + W * 0.55
        perna = op(El(w=wl), [rc(wl - v - 1, -1, wl + 1, cap - t)], 'd')
        return perna + mover(Xn, wl - v * 0.6, 0)
    def rha():
        return Pn_ + corta((v * 0.5, ybP + v * 0.5), (wP_ * 0.95, 0), v * 1.05, (0, 0, wP_ + v, ybP))
    def shha():
        return [rc(0, 0, v, cap, bl=c, br=c, tl=c, tr=c)] + arco(0, W, cap, cap * 0.6)
    def gancho_meio(xstem):  # shoulder out of a stem at mid height, hooking under (Ԡ Ԣ)
        w1 = xstem + max(W * 0.72, 2 * v + W * 0.4)
        return w1, arco(xstem, w1, cap, cap * 0.5)
    def Lmeio(h=cap, d=dd, u=up):
        w1, a_ = gancho_meio(wL_ - v); return El() + a_ + gancho(w1, d)
    def Hmeio(h=cap, d=dd, u=up):
        w1, a_ = gancho_meio(W - v); return Hn + a_ + gancho(w1, d)
    sup_caps = {
        0x500: (lambda h=cap, d=dd, u=up: soft_esp, Bw, S),
        0x502: (lambda h=cap, d=dd, u=up: soft_esp + gancho_u(wSoft), Bw, Er),
        0x504: (lambda h=cap, d=dd, u=up: Ze() + [rc(zx[0], 0, zx[1], R + t), rc(zx[1] - R - 1, 0, zx[1], t)] + gancho_u(zx[1]), lsb('3'), Er),
        0x506: (lambda h=cap, d=dd, u=up: Ze() + [rc(zx[0], -d, zx[1], R + t, bl=c, br=c), rc(zx[1] - R - 1, 0, zx[1], t)], lsb('3'), rsb('3')),
        0x508: (lambda h=cap, d=dd, u=up: El() + gancho_u(wL_), Kd * 1.6, Er),
        0x50A: (lambda h=cap, d=dd, u=up: Hn + gancho_u(W), S, Er),
        0x50C: (lambda h=cap, d=dd, u=up: op(Cn, [rc(cx_[0] - r - 1, ym + t / 2, wC + 1, cap + 1)], 'd') + [rc(cx_[0] - r - 2, cap - t, wC - v * 0.2, cap, tr=c, br=c), rc(cx_[0], cap * 0.2, cx_[1], ym + t / 2, tl=c, tr=c)], Rd, S),
        0x50E: (lambda h=cap, d=dd, u=up: Tn + gancho_u(wT / 2 + v / 2), Tl, Er),
        0x510: (lambda h=cap, d=dd, u=up: norm(espelhar_h(Ze(), w3_ / 2)), rsb('3'), lsb('3')),
        0x512: (lambda h=cap, d=dd, u=up: El() + gancho(wL_, d), Kd * 1.6, S),
        0x514: (lambda h=cap, d=dd, u=up: lha(), Kd * 1.6, rsb('X')),
        0x516: (lambda h=cap, d=dd, u=up: rha(), S, Kd),
        0x518: (lambda h=cap, d=dd, u=up: norm(Ya()) + mover(barrasE, wYa - v, 0), Rl, Er),
        0x51E: (lambda h=cap, d=dd, u=up: Kn + [rc(max(cortes_h(Kn, cap - 1)) - v * 0.9, cap - t, max(cortes_h(Kn, cap - 1)) + W * 0.16, cap, tr=c, br=c)], S, Er),
        0x520: (Lmeio, Kd * 1.6, Rd * 0.8),
        0x522: (Hmeio, S, Rd * 0.8),
        0x524: (lambda h=cap, d=dd, u=up: Pe() + cauda(W, d), S, S * 0.55),
        0x526: (lambda h=cap, d=dd, u=up: shha() + cauda(W, d), S, S * 0.55),
        0x528: (lambda h=cap, d=dd, u=up: Hn + gancho(v, d), S, S),
        0x52A: (lambda h=cap, d=dd, u=up: Zhe() + dfeet(bbox(Zhe())[2] / 2 - max(W * 0.28, v * 1.45), bbox(Zhe())[2] / 2 + max(W * 0.28, v * 1.45), d), Kd, Kd),
        0x52C: (lambda h=cap, d=dd, u=up: Che() + dfeet(W + v * 0.6 - max(W * 0.55, v * 2.9), W + v * 0.6, d), S, S * 0.55),
        0x52E: (lambda h=cap, d=dd, u=up: El() + cauda(wL_, d), Kd * 1.6, S * 0.55),
    }
    for cp, (fn, l, rr) in sup_caps.items():
        glifo(cp, fn(), l, rr)
        glifo(cp + 1, pequena(fn(cap, dd_l / sy, up_l / sy)), l * fl, rr * fl)
    # Latin forms for the lowercase where they are the same letter
    dn = norm(C('d')); wd = bbox(dn)[2]
    glifo(0x501, dn, lsb('d'), rsb('d'))
    glifo(0x503, dn + gancho_u(wd, xh * 0.32, wn * 0.36), lsb('d'), Er * fl)
    hn_ = norm(C('h')); wh_ = bbox(hn_)[2]
    glifo(0x527, hn_ + cauda(wh_, dd_l), lsb('h'), S * 0.55 * fl)
    for cp, ch in [(0x51A, 'Q'), (0x51B, 'q'), (0x51C, 'W'), (0x51D, 'w')]:
        alias(cp, ch)

    write_glyphs(f, novos, mapa)
    return len(novos), len(mapa)
