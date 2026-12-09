"""Characters Rajdhani does not have, built from the font's own parts
(after chamfering, every outline is made of straight lines only):
the rest of Latin-1 and Latin Extended-A, punctuation, symbols and
currencies (add_western), and the whole monotonic Greek alphabet
(add_greek). drop_devanagari removes Rajdhani's Devanagari."""
import math, unicodedata
import pathops
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib.removeOverlaps import removeOverlaps

# ---------- geometry (all polygons; clockwise = outer contour) ----------
def contornos(gs, nome):
    rec = DecomposingRecordingPen(gs); gs[nome].draw(rec)
    cs, cur = [], None
    for op, a in rec.value:
        if op == 'moveTo': cur = [a[0]]
        elif op == 'lineTo': cur.append(a[0])
        elif op == 'qCurveTo': cur.extend(p for p in a if p is not None)
        elif op in ('closePath', 'endPath'):
            if cur and len(cur) > 2:
                if cur[0] == cur[-1]: cur.pop()
                cs.append(cur)
            cur = None
    return cs

def _bkey(c):
    """Identify a contour by its box (start point and rounding may differ)."""
    b = bbox([c]); return tuple(round(v / 3) for v in b)


def bbox(cs):
    xs = [x for c in cs for x, _ in c]; ys = [y for c in cs for _, y in c]
    return min(xs), min(ys), max(xs), max(ys)

def mover(cs, dx=0, dy=0): return [[(x+dx, y+dy) for x, y in c] for c in cs]
def escalar(cs, s, ox=0, oy=0): return [[(ox+(x-ox)*s, oy+(y-oy)*s) for x, y in c] for c in cs]
def espelhar_h(cs, eixo): return [list(reversed([(2*eixo-x, y) for x, y in c])) for c in cs]
def inclinar(cs, k, y0): return [[(x+(y-y0)*k, y) for x, y in c] for c in cs]
def girar(cs, ang, cx, cy):
    a = math.radians(ang); ca, sa = math.cos(a), math.sin(a)
    return [[(cx+(x-cx)*ca-(y-cy)*sa, cy+(x-cx)*sa+(y-cy)*ca) for x, y in c] for c in cs]

def engordar(cs, d):
    """Offset every edge outwards by d (uniform emboldening)."""
    out = []
    for pts in cs:
        n = len(pts); res = []
        def lin(i):
            (x0, y0), (x1, y1) = pts[i], pts[(i+1) % n]
            l = math.hypot(x1-x0, y1-y0) or 1
            nx, ny = -(y1-y0)/l, (x1-x0)/l
            return (x0+nx*d, y0+ny*d), (x1-x0, y1-y0), (nx, ny)
        for i in range(n):
            p1, d1, n1 = lin(i-1); p2, d2, n2 = lin(i)
            den = d1[0]*d2[1]-d1[1]*d2[0]
            q = pts[i]
            if abs(den) < 1e-6:
                res.append((q[0]+n2[0]*d, q[1]+n2[1]*d)); continue
            t = ((p2[0]-p1[0])*d2[1]-(p2[1]-p1[1])*d2[0])/den
            x, y = p1[0]+t*d1[0], p1[1]+t*d1[1]
            if math.hypot(x-q[0], y-q[1]) > 2.5*abs(d):  # very sharp corner: bevel it
                res.append((q[0]+n1[0]*d, q[1]+n1[1]*d)); res.append((q[0]+n2[0]*d, q[1]+n2[1]*d))
            else: res.append((x, y))
        out.append(res)
    return out

def barra(x0, y0, x1, y1, c):
    c = min(c, (x1-x0)/2.5, (y1-y0)/2.5)
    return [(x0, y1-c), (x0+c, y1), (x1-c, y1), (x1, y1-c), (x1, y0+c), (x1-c, y0), (x0+c, y0), (x0, y0+c)]

def anel(x0, y0, x1, y1, t, c):
    ext = barra(x0, y0, x1, y1, c)
    inn = list(reversed(barra(x0+t, y0+t, x1-t, y1-t, max(c-t*0.4, 2))))
    return [ext, inn]

def traco(p, q, w):
    """Rectangle of width w along p→q, clockwise."""
    dx, dy = q[0]-p[0], q[1]-p[1]; l = math.hypot(dx, dy)
    nx, ny = -dy/l*w/2, dx/l*w/2
    poly = [(p[0]-nx, p[1]-ny), (p[0]+nx, p[1]+ny), (q[0]+nx, q[1]+ny), (q[0]-nx, q[1]-ny)]
    return poly if area(poly) < 0 else list(reversed(poly))

def area(poly):
    return sum(poly[i][0]*poly[(i+1) % len(poly)][1]-poly[(i+1) % len(poly)][0]*poly[i][1] for i in range(len(poly)))/2

def polilinha(pts, w):
    """Stroke an open polyline with width w: straight ends, mitred joints
    (sharp corners, so square_chamfers can cut them at 45° later)."""
    h = w / 2
    def off(i, side):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        l = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / l * h * side, (x1 - x0) / l * h * side
        return (x0 + nx, y0 + ny), (x1 + nx, y1 + ny)
    def lado(side):
        segs = [off(i, side) for i in range(len(pts) - 1)]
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
    poly = lado(1) + list(reversed(lado(-1)))
    return [horario(poly)]


def cortes_v(cs, x):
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


def horario(c): return c if area(c) < 0 else list(reversed(c))

def para_path(cs):
    p = pathops.Path(); pen = p.getPen()
    for c in cs:
        pen.moveTo(c[0]); [pen.lineTo(q) for q in c[1:]]; pen.closePath()
    return p

def diferenca(a, b):
    r = pathops.op(para_path(a), para_path(b), pathops.PathOp.DIFFERENCE, clockwise=True)
    cs, cur = [], None
    for verb, pts in r:
        if verb == pathops.PathVerb.MOVE: cur = [pts[0]]
        elif verb == pathops.PathVerb.LINE: cur.append(pts[0])
        elif verb == pathops.PathVerb.CLOSE:
            if cur and cur[0] == cur[-1]: cur.pop()
            cs.append(cur); cur = None
    return cs

# ---------- Latin, punctuation, symbols ----------
def add_western(f):
    gs = f.getGlyphSet(); cmap = f.getBestCmap(); glyf = f['glyf']; hmtx = f['hmtx']
    G = lambda ch: cmap[ord(ch)]
    C = lambda ch: contornos(gs, G(ch))
    largura = lambda ch: hmtx[G(ch)][0]
    hb = bbox(C('l')); haste = hb[2]-hb[0]
    cap, xh = f['OS/2'].sCapHeight, f['OS/2'].sxHeight
    desc = bbox(C('p'))[1]
    mb = bbox(C('−')); eixo = (mb[1]+mb[3])/2; fina = mb[3]-mb[1]
    t = round(haste*0.8); ch = max(4, round(haste*0.12))
    sb = 40  # side bearing of the new glyphs
    S = 0.62  # scale of superiors, inferiors and ordinals
    novos = {}  # glyph name -> (contours, advance width)
    mapa = {}

    def pequeno(ch_, topo=None, base=None):
        cs = C(ch_); b = bbox(cs)
        cs = escalar(cs, S, b[0], 0); cs = engordar(cs, haste*(1-S)/2)
        b = bbox(cs)
        dy = (topo - b[3]) if topo is not None else (base - b[1])
        return mover(cs, -b[0], dy)

    def glifo(cp, cs, adv=None, nome=None):
        b = bbox(cs); cs = mover(cs, sb-b[0], 0)
        w = adv or round(b[2]-b[0]+2*sb)
        nome = nome or f'uni{cp:04X}'
        novos[nome] = (cs, w); mapa[cp] = nome

    def alias(cp, ch_): mapa[cp] = G(ch_) if isinstance(ch_, str) and len(ch_) == 1 else ch_

    # Superiors, inferiors, ordinals
    sup = {0x2070: '0', 0xB9: '1', 0xB2: '2', 0xB3: '3', **{0x2074+i: str(4+i) for i in range(6)}}
    for cp, d in sup.items(): glifo(cp, pequeno(d, topo=cap))
    for i in range(10): glifo(0x2080+i, pequeno(str(i), base=desc+10))
    for cp, l in ((0xAA, 'a'), (0xBA, 'o')):
        cs = pequeno(l, topo=cap); b = bbox(cs)
        cs.append(barra(b[0], b[1]-t*0.9-t, b[2], b[1]-t*0.9, ch))
        glifo(cp, cs)
    # Fractions
    barra_f = C('⁄'); bf = bbox(barra_f)
    for cp, (n, d) in {0xBC: ('1', '4'), 0xBD: ('1', '2'), 0xBE: ('3', '4')}.items():
        num = pequeno(n, topo=cap); den = pequeno(d, base=0)
        bn = bbox(num); x = bn[2] - (bf[2]-bf[0])*0.28
        sl = mover(barra_f, x-bf[0], 0); bs = bbox(sl)
        den = mover(den, bs[2]-(bf[2]-bf[0])*0.28, 0)
        glifo(cp, num + sl + den)
    # µ
    cs = C('u'); b = bbox(cs)
    cs.append(barra(b[0], desc, b[0]+haste, b[1]+60, ch)); glifo(0xB5, cs, largura('u'))
    # ¬
    cs = C('−'); b = bbox(cs)
    cs.append(barra(b[2]-haste, b[1]-(b[2]-b[0])*0.32, b[2], b[3], ch)); glifo(0xAC, cs, largura('−'))
    # ¤
    lado = cap*0.5; x0, y0 = 60, eixo-lado/2
    cs = anel(x0, y0, x0+lado, y0+lado, haste*0.9, haste*0.9)
    k = haste*1.3
    for cx, cy, sx_, sy_ in ((x0, y0, -1, -1), (x0+lado, y0, 1, -1), (x0, y0+lado, -1, 1), (x0+lado, y0+lado, 1, 1)):
        cs += polilinha([(cx-sx_*haste*1.2, cy-sy_*haste*1.2), (cx+sx_*k*0.7, cy+sy_*k*0.7)], haste*0.9)
    glifo(0xA4, cs)
    alias(0xAD, '-')  # soft hyphen
    # Missing accented letters (accent copied from a letter that has it)
    def acento_de(com, sem):
        a, s = C(com), C(sem); conj = {_bkey(c) for c in s}
        extra = [c for c in a if _bkey(c) not in conj]
        bs = bbox(s); return extra, (bs[0]+bs[2])/2
    def acentuar(cp, base, com, sem):
        ext, cx = acento_de(com, sem); bb = bbox(C(base))
        cs = C(base) + mover(ext, (bb[0]+bb[2])/2 - cx, 0)
        novos[f'uni{cp:04X}'] = (cs, largura(base)); mapa[cp] = f'uni{cp:04X}'
    acentuar(0x108, 'C', 'Ê', 'E'); acentuar(0x109, 'c', 'ê', 'e'); acentuar(0x124, 'H', 'Ê', 'E')
    acentuar(0x129, 'ı', 'ñ', 'n')  # Rajdhani's narrow ĩ tilde crosses itself once chamfered
    acentuar(0x21A, 'T', 'Ș', 'S'); acentuar(0x21B, 't', 'ș', 's')
    # ȷ (dotless j)
    cs = [c for c in C('j') if bbox([c])[1] < xh*0.5]
    novos['uni0237'] = (cs, largura('j')); mapa[0x237] = 'uni0237'
    # ĸ (kra)
    cs = C('K'); b = bbox(cs); cs = [[(x, y*xh/cap) for x, y in c] for c in cs]
    cs = engordar(cs, haste*(1-xh/cap)/4); glifo(0x138, cs)
    # ŉ
    q = C('’'); bq = bbox(q); n = mover(C('n'), bq[2]+20-bbox(C('n'))[0], 0)
    glifo(0x149, q + n)
    # ſ (long s: f without the crossbar)
    fb = bbox(C('f'))
    cs = diferenca(C('f'), [barra(fb[0]-10, 450, 120, 516, 0), barra(171, 450, fb[2]+10, 516, 0)])
    if cs: novos['longs'] = (cs, largura('f')); mapa[0x17F] = 'longs'
    # Digraphs (DŽ, Lj …)
    for cp, (a, b_) in {0x1C4: 'DŽ', 0x1C5: 'Dž', 0x1C6: 'dž', 0x1C7: 'LJ', 0x1C8: 'Lj', 0x1C9: 'lj', 0x1CA: 'NJ', 0x1CB: 'Nj', 0x1CC: 'nj'}.items():
        cs = C(a) + mover(C(b_), largura(a), 0)
        novos[f'uni{cp:04X}'] = (cs, largura(a)+largura(b_)); mapa[cp] = f'uni{cp:04X}'
    # Punctuation
    alias(0x2010, '-'); alias(0x2011, '-'); alias(0x2012, '–'); alias(0x2015, '—')
    p1 = inclinar(C("'"), 0.28, bbox(C("'"))[1]); glifo(0x2032, p1)
    b1 = bbox(p1); glifo(0x2033, p1 + mover(p1, b1[2]-b1[0]+haste*0.6, 0))
    for cp, ch_ in ((0x201B, '’'), (0x201F, '”')):
        cs = C(ch_); b = bbox(cs); glifo(cp, espelhar_h(cs, (b[0]+b[2])/2))
    qb, eb = bbox(C('?')), bbox(C('!'))
    glifo(0x203D, C('?') + mover(C('!'), (qb[0]+qb[2])/2-(eb[0]+eb[2])/2 + haste*0.3, 0))
    # Arrows
    L = 520; hd = 150; y = eixo
    seta = [barra(0, y-fina/2, L-hd*0.6, y+fina/2, 0), [(L-hd, y+hd*0.75), (L, y), (L-hd, y-hd*0.75)]]
    seta[1] = horario(seta[1])
    cx = L/2
    for cp, ang in ((0x2192, 0), (0x2191, 90), (0x2190, 180), (0x2193, 270)):
        glifo(cp, girar(seta, ang, cx, y))
    # Math
    lado = cap*0.42; r0 = eixo-lado/2
    glifo(0x221E, anel(0, r0, lado, r0+lado, haste*0.9, lado*0.3) + anel(lado-haste*0.9, r0, 2*lado-haste*0.9, r0+lado, haste*0.9, lado*0.3))
    glifo(0x221A, polilinha([(0, eixo), (90, eixo+40), (210, 0+haste/2), (330, cap+40), (470, cap+40)], haste))
    glifo(0x2211, polilinha([(400, cap-haste/2), (40, cap-haste/2), (250, cap/2), (40, haste/2), (400, haste/2)], haste))
    glifo(0x220F, [barra(0, cap-haste, 420, cap, ch), barra(50, 0, 50+haste, cap, ch), barra(370-haste, 0, 370, cap, ch)])
    alias(0x3A9, G('Ω') if ord('Ω') in cmap else 'uni2126')
    mapa[0x3A9] = cmap[0x2126]
    mapa[0x394] = cmap[0x2206]
    # №
    o = pequeno('o', topo=cap); bo = bbox(o); o.append(barra(bo[0], bo[1]-t*1.9, bo[2], bo[1]-t*0.9, ch))
    nb = bbox(C('N')); glifo(0x2116, C('N') + mover(o, nb[2]+40, 0))
    # Currencies
    def moeda(cp, base, extras_fn):
        cs = C(base); b = bbox(cs); glifo(cp, cs + extras_fn(b))
    moeda(0x20BD, 'P', lambda b: [barra(b[0]-(b[2]-b[0])*0.25, cap*0.2, b[0]+(b[2]-b[0])*0.6, cap*0.2+fina, ch)])
    moeda(0x20B1, 'P', lambda b: [barra(b[0]-(b[2]-b[0])*0.22, cap*y_, b[2]+(b[2]-b[0])*0.1, cap*y_+fina, ch) for y_ in (0.6, 0.8)])
    moeda(0x20A9, 'W', lambda b: [barra(b[0]-20, cap*y_, b[2]+20, cap*y_+fina, ch) for y_ in (0.36, 0.56)])
    moeda(0x20B4, 'S', lambda b: [barra(b[0]-30, cap*y_, b[2]+30, cap*y_+fina, ch) for y_ in (0.36, 0.58)])
    moeda(0x20BF, 'B', lambda b: [barra(b[0]+(b[2]-b[0])*x_, yy, b[0]+(b[2]-b[0])*x_+haste*0.8, yy+110, ch) for x_ in (0.25, 0.55) for yy in (-90, cap-20)])
    moeda(0x20BA, 'L', lambda b: sum([polilinha([(b[0]-40, cap*y_), (b[0]+(b[2]-b[0])*0.75, cap*y_+130)], fina) for y_ in (0.32, 0.52)], []))

    write_glyphs(f, novos, mapa)
    return len(novos), len(mapa)

def drop_devanagari(f):
    """Remove Devanagari (Rajdhani is a Latin + Devanagari font)."""
    from fontTools import subset
    fora = set(range(0x900, 0x980)) | set(range(0xA8E0, 0xA900)) | set(range(0x1CD0, 0x1D00)) | {0x25CC, 0x200C, 0x200D}
    manter = [u for u in f.getBestCmap() if u not in fora]
    o = subset.Options()
    o.layout_features = ['*']; o.name_IDs = ['*']; o.name_languages = ['*']; o.name_legacy = True
    o.glyph_names = True; o.notdef_outline = True; o.recommended_glyphs = True
    o.hinting = False; o.legacy_kern = True; o.prune_unicode_ranges = True
    s = subset.Subsetter(o); s.populate(unicodes=manter); s.subset(f)
    for t in ('GSUB', 'GPOS'):  # they only had Devanagari rules
        if t in f and not f[t].table.FeatureList.FeatureRecord: del f[t]


def write_glyphs(f, novos, mapa):
    glyf = f['glyf']; hmtx = f['hmtx']
    go = list(f.getGlyphOrder())
    for nome, (cs, w) in novos.items():
        pen = TTGlyphPen(None)
        for c in cs:
            pen.moveTo((round(c[0][0]), round(c[0][1]))); [pen.lineTo((round(x), round(y))) for x, y in c[1:]]; pen.closePath()
        if nome not in go: go.append(nome)
        glyf.glyphs[nome] = pen.glyph()
    f.setGlyphOrder(go); glyf.setGlyphOrder(go)
    for nome, (cs, w) in novos.items():
        glyf[nome].recalcBounds(glyf); hmtx[nome] = (w, glyf[nome].xMin)
    removeOverlaps(f, list(novos))
    for nome in novos:
        glyf[nome].recalcBounds(glyf); hmtx[nome] = (hmtx[nome][0], getattr(glyf[nome], 'xMin', 0))
    for tab in f['cmap'].tables:
        if tab.isUnicode():
            for cp, nome in mapa.items():
                if tab.format == 4 and cp > 0xFFFF: continue
                tab.cmap[cp] = nome



def add_greek(f):
    """The complete modern (monotonic) Greek alphabet, in the font's design."""
    gs = f.getGlyphSet(); cmap = f.getBestCmap(); hmtx = f['hmtx']
    G = lambda ch: cmap[ord(ch)]
    C = lambda ch: contornos(gs, G(ch))
    larg = lambda ch: hmtx[G(ch)][0]
    hb = bbox(C('l')); h = hb[2]-hb[0]
    cap, xh = f['OS/2'].sCapHeight, f['OS/2'].sxHeight
    asc = hb[3]; desc = bbox(C('p'))[1]
    ch = max(4, round(h*0.12)); ci = round(h*0.45)  # small chamfer / outer-corner chamfer
    sb = 40
    novos, mapa = {}, {}
    feitos = {}  # Greek letter -> contours (for the accented ones)

    def glifo(letra, cs, adv=None):
        b = bbox(cs); cs = mover(cs, sb-b[0], 0)
        w = adv or round(b[2]-b[0]+2*sb)
        nome = f'uni{ord(letra):04X}'
        novos[nome] = (cs, w); mapa[ord(letra)] = nome; feitos[letra] = (cs, w)

    def apelido(letra, latina):
        mapa[ord(letra)] = G(latina) if len(latina) == 1 else latina
        feitos[letra] = (C(latina) if len(latina) == 1 else None, larg(latina) if len(latina) == 1 else None)

    def cs_de(letra):
        cs, w = feitos[letra]
        return [list(c) for c in cs], w

    R = lambda x0, y0, x1, y1, c=None: barra(x0, y0, x1, y1, ch if c is None else c)
    from cyrillic import engordar_xy, op, rc
    Eg = C('E'); bEg = bbox(Eg); ysE = cortes_v(Eg, (bEg[0]+h+bEg[2])/2); t = ysE[1]-ysE[0]   # bar thickness of E

    def corta(p, q, w, caixa):  # stroke p→q run on past both ends, then cut by the box
        dx, dy = q[0]-p[0], q[1]-p[1]; l = math.hypot(dx, dy); e = w*2
        p = (p[0]-dx/l*e, p[1]-dy/l*e); q = (q[0]+dx/l*e, q[1]+dy/l*e)
        return op(polilinha([p, q], w), [rc(*caixa)], 'i')

    # ---------- capitals ----------
    for g, l in zip('ΑΒΕΖΗΙΚΜΝΟΡΤΥΧ', 'ABEZHIKMNOPTYX'): apelido(g, l)
    E = bbox(C('E')); lw = E[2]-E[0]  # reference width
    glifo('Γ', [R(0, 0, h, cap), R(0, cap-t, lw*0.95, cap)])
    mapa[0x394] = cmap[0x2206]; feitos['Δ'] = (contornos(gs, cmap[0x2206]), hmtx[cmap[0x2206]][0])
    O = C('O'); bo = bbox(O); m = (bo[1]+bo[3])/2
    ins = h + (bo[2]-bo[0]-2*h)*0.2   # the bar stays clear of the sides in every weight
    glifo('Θ', O + [R(bo[0]+ins, m-t/2, bo[2]-ins, m+t/2)])
    V = C('V'); bv = bbox(V); glifo('Λ', girar(V, 180, (bv[0]+bv[2])/2, (bv[1]+bv[3])/2))
    glifo('Ξ', [R(0, cap-t, lw*1.05, cap), R(lw*0.15, cap/2-t/2, lw*0.9, cap/2+t/2), R(0, 0, lw*1.05, t)])
    mapa[0x3A0] = cmap[0x3A0]; feitos['Π'] = (contornos(gs, cmap[0x3A0]), hmtx[cmap[0x3A0]][0])
    mapa[0x3A3] = cmap[0x3A3]; feitos['Σ'] = (contornos(gs, cmap[0x3A3]), hmtx[cmap[0x3A3]][0])
    fw = cap*0.95
    glifo('Φ', anel(0, cap*0.14, fw, cap*0.86, h, ci*1.6) + [R(fw/2-h/2, 0, fw/2+h/2, cap, ch)])
    pw = cap*0.9
    glifo('Ψ', [R(0, cap*0.32, h, cap, ch), R(pw-h, cap*0.32, pw, cap, ch),
                [(0, cap*0.32+ci*1.5), (ci*1.5, cap*0.32), (pw-ci*1.5, cap*0.32), (pw, cap*0.32+ci*1.5), (pw, cap*0.32+ci*1.5+h), (pw-h, cap*0.32+ci*1.5+h*0.6), (pw-h, cap*0.32+h), (h, cap*0.32+h), (h, cap*0.32+ci*1.5+h*0.6), (0, cap*0.32+ci*1.5+h)][::-1],
                R(pw/2-h/2, 0, pw/2+h/2, cap, ch)])
    mapa[0x3A9] = cmap[0x2126]; feitos['Ω'] = (contornos(gs, cmap[0x2126]), hmtx[cmap[0x2126]][0])

    # ---------- lowercase ----------
    a = C('a'); ba = bbox(a)
    glifo('α', a + [R(ba[2]-h, 0, ba[2]+h*1.1, h, ch)])
    from cyrillic import engordar_xy, op, rc
    B = C('B'); bB = bbox(B); B = [[(bB[0]+(x-bB[0])*0.88, y*asc/cap) for x, y in c] for c in B]
    tB = cortes_v(B, (bbox(B)[0]+bbox(B)[2])/2); tB = tB[1]-tB[0]   # bar after stretching
    B = engordar_xy(B, h*0.06, -(tB - tB*cap/asc)/2)                   # stem and bars back to weight
    from cyrillic import snap45
    B = snap45(B, math.degrees(math.atan2(asc/cap, 0.88)))           # corner cuts back to 45°
    bx = bbox(B)[0]
    glifo('β', B + [R(bx, desc, bx+h, h*2, ch)])
    v = C('v'); bv = bbox(v); cx = (bv[0]+bv[2])/2
    glifo('γ', v + [R(cx-h/2, desc, cx+h/2, h, ch)])
    o = C('o'); bo = bbox(o); ow = bo[2]-bo[0]
    glifo('δ', o + [rc(bo[0], xh-h*2, bo[0]+h, asc, tl=ci), rc(bo[0], asc-t, bo[2]-h*0.2, asc, tl=ci, tr=ch, br=ch)])
    c_ = C('c'); bc = bbox(c_)
    glifo('ε', c_ + [R(bc[0], xh/2-h/2, bc[0]+(bc[2]-bc[0])*0.78, xh/2+h/2)])
    zw = ow*0.95
    def zeta(extra=()):
        cs = [R(h*0.1, asc-t, zw, asc)]
        topo = (zw-h*0.55, asc-t/2); dob = (h*0.55, h*1.2)
        dx, dy = topo[0]-dob[0], topo[1]-dob[1]; l = math.hypot(dx, dy)
        topo = (topo[0]+dx/l*h*2, topo[1]+dy/l*h*2)   # runs on into the top bar, cut there
        cs += op(polilinha([topo, dob, (h*0.55, -h)], h), [rc(0, 0, zw, asc-t/2)], 'i')
        cs += [R(0, 0, zw, t), R(zw-h, desc, zw, t)]
        return cs + list(extra)
    glifo('ζ', zeta())
    n = C('n'); bn = bbox(n)
    glifo('η', n + [R(bn[2]-h, desc, bn[2], h*2, ch)])
    z = C('0'); bz = bbox(z); z = [[(x, y*asc/cap) for x, y in c] for c in z]; bz = bbox(z)
    glifo('θ', z + [R(bz[0]+h, asc/2-h/2, bz[2]-h, asc/2+h/2)])
    i_ = contornos(gs, cmap[0x131]); bi = bbox(i_)
    glifo('ι', i_ + [R(bi[0], 0, bi[2]+h*1.3, h, ch)])
    mapa[0x3BA] = cmap[0x138]; feitos['κ'] = (contornos(gs, cmap[0x138]), hmtx[cmap[0x138]][0])
    lw2 = ow*1.0 + h*0.6
    def corta(p, q, w, caixa):  # stroke p→q run on past both ends, then cut by the box
        dx, dy = q[0]-p[0], q[1]-p[1]; l = math.hypot(dx, dy); e = w*2
        p = (p[0]-dx/l*e, p[1]-dy/l*e); q = (q[0]+dx/l*e, q[1]+dy/l*e)
        return op(polilinha([p, q], w), [rc(*caixa)], 'i')
    longo = corta((h*1.2, asc-h/2), (lw2-h*0.55, 0), h*1.08, (0, 0, lw2, asc))
    xm = h*1.2 + (lw2-h*1.75)*0.5; ymeio = asc - h/2 - (asc-h/2)*0.5
    curto = corta((xm, ymeio), (h*0.55, 0), h*1.08, (0, 0, lw2, ymeio))
    xf = max(cortes_h(longo, asc-h+0.5))   # the flag ends flush with the stroke's right edge
    glifo('λ', longo + curto + [R(0, asc-h, xf, asc, ch)])
    mapa[0x3BC] = cmap[0xB5]; feitos['μ'] = (contornos(gs, cmap[0xB5]), hmtx[cmap[0xB5]][0])
    apelido('ν', 'v')
    glifo('ξ', zeta([R(h*0.6, (asc+t)/2-t/2, zw*0.85, (asc+t)/2+t/2)]))
    apelido('ο', 'o')
    pw2 = ow*1.12
    glifo('π', [R(0, xh-t, pw2, xh), R(pw2*0.18, 0, pw2*0.18+h, xh, ch), R(pw2*0.78-h, 0, pw2*0.78, xh, ch)])
    glifo('ρ', o + [R(bo[0], desc, bo[0]+h, h*2, ch)])
    glifo('ς', c_ + [R(bc[2]-h*1.1, desc, bc[2], h, ch)])
    tO = cortes_v(o, (bo[0]+bo[2])/2); tO = tO[-1]-tO[-2]   # top stroke of o
    glifo('σ', o + [rc((bo[0]+bo[2])/2, xh-tO, bo[2]+ow*0.32, xh, tr=ch, br=ch)])
    tw = ow*0.95
    glifo('τ', [R(0, xh-t, tw, xh, ch), R(tw/2-h/2, 0, tw/2+h/2, xh, ch), R(tw/2-h/2, 0, tw/2+h*1.4, t, ch)])
    u = C('u'); bu = bbox(u)
    glifo('υ', u)
    glifo('φ', anel(0, 0, ow*1.15, xh, h, ci*1.4) + [R(ow*1.15/2-h/2, desc, ow*1.15/2+h/2, asc*0.92, ch)])
    x = C('x'); bx = bbox(x)
    glifo('χ', [[(px, desc + (py-bx[1])*(xh-desc)/(bx[3]-bx[1])) for px, py in c] for c in x])
    # ψ: u widened in the middle so the stem has room on both sides
    cw = bu[2]-bu[0]-2*h; cc = max(cw*0.55, h*0.75); dxu = max(0, 2*cc+h-cw)
    mx = (bu[0]+bu[2])/2
    uu = [[(x+dxu if x > mx else x, y) for x, y in c] for c in u]
    glifo('ψ', uu + [R(mx+dxu/2-h/2, desc, mx+dxu/2+h/2, asc*0.92, ch)])
    ww = ow*1.45
    glifo('ω', [[(0, xh), (h, xh), (h, ci+h*0.6), (ci+h*0.6, h), (ww/2-h/2, h), (ww/2-h/2, xh*0.62), (ww/2+h/2, xh*0.62), (ww/2+h/2, h),
                 (ww-ci-h*0.6, h), (ww-h, ci+h*0.6), (ww-h, xh), (ww, xh), (ww, ci), (ww-ci, 0), (ci, 0), (0, ci)][::-1]])

    # ---------- accents ----------
    def extra(com, sem):
        A, S_ = C(com), C(sem); conj = {_bkey(c) for c in S_}
        return [c for c in A if _bkey(c) not in conj]
    agudo = extra('á', 'a'); ba_ = bbox(agudo)
    tonos = agudo  # the acute is already a 45° bar (marks.py)
    tonos = mover(tonos, -bbox(tonos)[0], -bbox(tonos)[1])
    tb = bbox(tonos); tw_, th = tb[2], tb[3]
    trema = extra('ä', 'a'); bt = bbox(trema); trema = mover(trema, -bt[0], -bt[1]); bt = bbox(trema)
    tremaM = extra('Ä', 'A'); bT = bbox(tremaM); tremaM = mover(tremaM, -bT[0], -bT[1]); bT = bbox(tremaM)
    ay = bbox(agudo)[1]  # accent height on lowercase
    ayM = bbox(extra('Á', 'A'))[1]

    # ΄ ΅ spacing accents
    glifo('΄', mover(tonos, 0, ayM))
    # dialytika + tonos: the dots move apart and the tonos sits between them
    pingos = sorted(trema, key=lambda c: bbox([c])[0])
    esq, dir_ = pingos[0], pingos[-1]; pw_ = bbox([esq])[2]-bbox([esq])[0]
    vao = tw_ + h*0.7
    dt = mover([esq], 0, ay) + mover([dir_], pw_ + vao - (bbox([dir_])[0]-bbox([esq])[0]) + pw_*0.0, ay) \
         + mover(tonos, pw_ + h*0.35, ay + th*0.1)
    glifo('΅', dt)
    # lowercase with tonos / dialytika
    def sobre(letra, acento, y):
        cs, w = cs_de(letra); b = bbox(cs); ab = bbox(acento)
        return cs + mover(acento, (b[0]+b[2])/2-(ab[0]+ab[2])/2, y), w
    for com, base in zip('άέήίόύώ', 'αεηιουω'):
        cs, w = sobre(base, tonos, ay); glifo(com, cs, w)
    for com, base in zip('ϊϋ', 'ιυ'):
        cs, w = sobre(base, trema, ay); glifo(com, cs, w)
    dt0 = mover(dt, 0, -ay)
    for com, base in zip('ΐΰ', 'ιυ'):
        cs, w = sobre(base, dt0, ay); glifo(com, cs, w)
    # capitals with tonos: the accent goes to the upper left
    for com, base in zip('ΆΈΉΊΌΎΏ', 'ΑΕΗΙΟΥΩ'):
        cs, w = cs_de(base); b = bbox(cs)
        t_ = mover(tonos, b[0]-tw_-h*0.15, cap-th*0.75)
        glifo(com, cs + t_)
    for com, base in zip('ΪΫ', 'ΙΥ'):
        cs, w = cs_de(base); b = bbox(cs)
        glifo(com, cs + mover(tremaM, (b[0]+b[2])/2-bT[2]/2, ayM), w)
    # Greek punctuation
    mapa[0x37E] = G(';'); mapa[0x387] = G('·')
    write_glyphs(f, novos, mapa)
    return len(novos), len(mapa)
