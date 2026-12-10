"""Monospaced variant of a font that is already chamfered (straight lines
only). Wide glyphs are squeezed horizontally and emboldened horizontally
only, so the stems keep their weight; narrow glyphs are centred; i, l, I,
j and 1 get chamfered serifs; zero gets a bar."""
import math, unicodedata
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.boundsPen import BoundsPen

def contornos(rec):
    cs, cur = [], None
    for op, args in rec.value:
        if op == 'moveTo': cur = [args[0]]
        elif op == 'lineTo': cur.append(args[0])
        elif op == 'qCurveTo': cur.extend(a for a in args if a is not None)
        elif op in ('closePath', 'endPath'):
            if cur and len(cur) > 2:
                if cur[0] == cur[-1]: cur.pop()
                cs.append(cur)
            cur = None
    return cs

def engordar_h(pts, d):
    """Move every edge outwards by d, horizontally only."""
    n = len(pts); out = []
    def desl(i):
        (x0, y0), (x1, y1) = pts[i], pts[(i+1) % n]
        nx = -(y1 - y0)  # outward normal (clockwise contour, y up)
        s = 0 if abs(nx) < 1e-6 else (d if nx > 0 else -d)
        return s
    for i in range(n):
        p_prev, p, p_next = pts[i-1], pts[i], pts[(i+1) % n]
        s1, s2 = desl(i-1), desl(i)
        if s1 == s2: out.append((p[0]+s1, p[1])); continue
        # intersection of the two shifted edges
        a0 = (p_prev[0]+s1, p_prev[1]); a1 = (p[0]+s1, p[1])
        b0 = (p[0]+s2, p[1]); b1 = (p_next[0]+s2, p_next[1])
        dx1, dy1 = a1[0]-a0[0], a1[1]-a0[1]; dx2, dy2 = b1[0]-b0[0], b1[1]-b0[1]
        den = dx1*dy2 - dy1*dx2
        if abs(den) < 1e-9 or abs(dy1) < 1e-6 and abs(dy2) < 1e-6:
            out.append((p[0]+(s1 or s2), p[1])); continue
        t = ((b0[0]-a0[0])*dy2 - (b0[1]-a0[1])*dx2) / den
        x, y = a0[0]+t*dx1, a0[1]+t*dy1
        if abs(y - p[1]) > 1: out.append((p[0]+(s1 if abs(dy1) > abs(dy2) else s2), p[1]))
        else: out.append((x, p[1]))
    return out

def _cortes_h(cs, y):
    xs = []
    for c in cs:
        for i in range(len(c)):
            (x0, y0), (x1, y1) = c[i], c[(i + 1) % len(c)]
            if (y0 - y) * (y1 - y) < 0:
                xs.append(x0 + (x1 - x0) * (y - y0) / (y1 - y0))
    return xs

def barra(x0, x1, y0, y1, c):
    """Chamfered rectangle, clockwise."""
    return [(x0, y1-c), (x0+c, y1), (x1-c, y1), (x1, y1-c), (x1, y0+c), (x1-c, y0), (x0+c, y0), (x0, y0+c)]

def make_monospace(f, W, margem=30):
    gs = f.getGlyphSet(); glyf = f['glyf']; hmtx = f['hmtx']; cmap = f.getBestCmap()
    # glyph → character; when a glyph serves several characters (Latin I is also
    # Cyrillic І and Ӏ), the lowest code point names it, so the Latin rules apply
    inv = {}
    for k, v in sorted(cmap.items()):
        inv.setdefault(v, chr(k))
    # stem width: the width of l
    bp = BoundsPen(gs); gs[cmap[ord('l')]].draw(bp); haste = bp.bounds[2]-bp.bounds[0]
    xh, cap = f['OS/2'].sxHeight, f['OS/2'].sCapHeight
    t = round(haste*0.85); ch = round(t*0.35)
    novos = {}
    for nome in f.getGlyphOrder():
        adv = hmtx[nome][0]
        if adv == 0: continue  # combining marks
        rec = DecomposingRecordingPen(gs); gs[nome].draw(rec)
        cs = contornos(rec)
        if not cs:
            novos[nome] = (None, W); continue
        xs = [p[0] for c in cs for p in c]
        xmin, xmax = min(xs), max(xs); tinta = xmax - xmin
        maxi = W - 2*margem
        sx = min(1, maxi / tinta) if tinta else 1
        d = haste*(1-sx)/2 if sx < 1 else 0
        if d:
            # very wide letters (Ш, Љ, Ѩ, Ǌ…): thicken back only as far as the counters
            # stay open — at least half a stem between strokes
            ys_ = [p[1] for c in cs for p in c]; y0_, y1_ = min(ys_), max(ys_)
            n = max(len(_cortes_h(cs, y0_ + (y1_ - y0_) * k)) // 2 for k in (0.2, 0.35, 0.5, 0.65, 0.8))
            if n > 1:
                cmin = max(haste * 0.55, 40)
                s_max = (maxi - (n - 1) * cmin) / n          # widest stem that leaves cmin between strokes
                d = min(d, max(0, (s_max - haste * sx) / 2))
        dx = (W - tinta*sx)/2
        nc = []
        for c in cs:
            pts = [((x-xmin)*sx + dx, y) for x, y in c]
            ys_c = [y for _, y in c]
            acento = min(ys_c) > xh * 0.95 and max(ys_c) - min(ys_c) < cap * 0.3   # dots, titlo…: squeeze only
            if d and not acento: pts = engordar_h(pts, d)
            nc.append(pts)
        ch_ = inv.get(nome, '')
        if ch_: ch_ = {'ı': 'i', 'ȷ': 'j', 'Ι': 'I'}.get(ch_, unicodedata.normalize('NFD', ch_)[0])
        meio = W/2
        hs = haste/2
        if ch_ == 'I':
            nc.append(barra(meio-W*0.28, meio+W*0.28, cap-t, cap, ch))
            nc.append(barra(meio-W*0.28, meio+W*0.28, 0, t, ch))
        elif ch_ in ('i', 'l', 'j'):
            topo = xh if ch_ in 'ij' else max(y for c in cs for _, y in c)
            haste_x = min(x for c in nc for x, y in c if y > 0 or ch_ != 'j') if ch_ != 'j' else None
            # stem: the contour that goes down from the x-height/top
            alvo = [c for c in nc if min(y for _, y in c) < topo*0.5]
            hx0 = min(x for x, _ in alvo[0]); hx1 = max(x for x, _ in alvo[0])
            if ch_ == 'j':
                hx0 = hx1 - haste
            # move the glyph so the stem is centred (i, l) or a little to the right (j)
            alvo_meio = meio + (W*0.08 if ch_ == 'j' else 0)
            desloc = alvo_meio - (hx0+hx1)/2
            nc = [[(x+desloc, y) for x, y in c] for c in nc]
            hx0 += desloc; hx1 += desloc
            nc.append(barra(hx0-W*0.2, hx1, topo-t, topo, ch))  # top-left serif
            if ch_ == 'i': nc.append(barra(meio-W*0.3, meio+W*0.3, 0, t, ch))
            if ch_ == 'l': nc.append(barra(hx0, hx1+W*0.22, 0, t, ch))
        elif ch_ == 'ι':
            # Greek iota: no Latin serifs (it must not read as i), but a longer foot
            alvo = [c for c in nc if min(y for _, y in c) < xh*0.5]
            hx0 = min(x for x, _ in alvo[0]); hx1 = hx0 + haste
            desloc = meio - W*0.12 - (hx0+hx1)/2
            nc = [[(x+desloc, y) for x, y in c] for c in nc]
            hx0 += desloc; hx1 += desloc
            nc.append(barra(hx0, hx1+W*0.3, 0, t, ch))
        elif ch_ == '0':
            # zero with a bar (never confused with O)
            alt = round(cap*0.28)
            nc.append(barra(meio-hs, meio+hs, cap/2-alt/2, cap/2+alt/2, round(ch*0.6)))
        elif ch_ == '1':
            nc.append(barra(meio-W*0.28, meio+W*0.28, 0, t, ch))
        novos[nome] = (nc, W)
    for nome, (nc, w) in novos.items():
        pen = TTGlyphPen(None)
        for c in (nc or []):
            pen.moveTo((round(c[0][0]), round(c[0][1])))
            for p in c[1:]: pen.lineTo((round(p[0]), round(p[1])))
            pen.closePath()
        g = pen.glyph(); glyf[nome] = g
    for nome, (nc, w) in novos.items():
        glyf[nome].recalcBounds(glyf)
        hmtx[nome] = (w, getattr(glyf[nome], 'xMin', 0))
    if 'GPOS' in f: del f['GPOS']
    f['post'].isFixedPitch = 1
    f['OS/2'].panose.bProportion = 9
    f['OS/2'].xAvgCharWidth = W
    f['hhea'].advanceWidthMax = max(v[0] for v in hmtx.metrics.values())
