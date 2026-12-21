"""Steps before and after the drawing: removing what Rajdhani had that
Haunted Bevel does not need, and the clean-up that font checkers
(fontbakery) look for."""

from fontTools import subset
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.removeOverlaps import removeOverlaps
from fontTools.ttLib.tables import ttProgram

from .chamfer import square_chamfers

MATH_SIGNS = "+−=<>×÷±≠≈≤≥¬∓∈∉∋⊂⊃⊆⊇∩∪∧∨≡⊥∥∠≪≫⊕⊗∘∗∴∵"  # these share the width of +
DEVANAGARI = (
    set(range(0x900, 0x980))
    | set(range(0xA8E0, 0xA900))  # Devanagari Extended
    | set(range(0x1CD0, 0x1D00))  # Vedic Extensions
    | {0x25CC, 0x200C, 0x200D}  # dotted circle, ZWNJ, ZWJ (only used by Devanagari)
)


# ---------- before the drawing ----------


def strip_hinting(font: TTFont):
    """The outlines change, so Rajdhani's TrueType hinting is removed
    (ttfautohint hints the new outlines at the end)."""
    for tag in ("fpgm", "prep", "cvt ", "hdmx", "LTSH", "VDMX"):
        if tag in font:
            del font[tag]
    for glyph in font["glyf"].glyphs.values():
        if hasattr(glyph, "program"):
            glyph.program = ttProgram.Program()
            glyph.program.fromBytecode(b"")


def drop_devanagari(font: TTFont):
    """Remove Devanagari (Rajdhani is a Latin + Devanagari font) and the
    OpenType rules, which were all for Devanagari."""
    kept = [u for u in font.getBestCmap() if u not in DEVANAGARI]
    options = subset.Options()
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    options.name_legacy = True
    options.glyph_names = True
    options.notdef_outline = True
    options.recommended_glyphs = True
    options.hinting = False
    options.legacy_kern = True
    options.prune_unicode_ranges = True
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=kept)
    subsetter.subset(font)
    for tag in ("GSUB", "GPOS"):
        if tag in font and not font[tag].table.FeatureList.FeatureRecord:
            del font[tag]


# ---------- after the drawing ----------


def _remove_from_cmap(font: TTFont, *codepoints: int):
    for table in font["cmap"].tables:
        for codepoint in codepoints:
            table.cmap.pop(codepoint, None)


def _remove_zero_length_segments(font: TTFont):
    """Overlap removal can leave a line to the point it starts from."""
    glyf = font["glyf"]
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.isComposite() or g.numberOfContours <= 0:
            continue
        recording = RecordingPen()
        g.draw(recording, glyf)
        kept, last = [], None
        for operator, args in recording.value:
            if operator == "lineTo" and args[0] == last:
                continue
            kept.append((operator, args))
            last = args[-1] if args else None
        if len(kept) != len(recording.value):
            pen = TTGlyphPen(None)
            for operator, args in kept:
                getattr(pen, operator)(*args)
            glyf[name] = pen.glyph()
            glyf[name].recalcBounds(glyf)


SPECK = 100  # contours smaller than this (units²) are leftovers of overlap removal


def _remove_specks(font: TTFont):
    """Overlap removal leaves specks where two shapes almost meet: a point
    that is a whole contour, or a sliver of a hole a few units across (Ӄ,
    ҝ, ², ⅔). Nothing that small is drawn on purpose."""
    glyf = font["glyf"]
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.isComposite() or g.numberOfContours <= 0:
            continue
        coords, ends = g.getCoordinates(glyf)[:2]
        start, kept = 0, []
        for end in ends:
            pts = coords[start : end + 1]
            twice = sum(
                pts[i][0] * pts[i - 1][1] - pts[i - 1][0] * pts[i][1] for i in range(len(pts))
            )
            if abs(twice) / 2 >= SPECK:
                kept.append(pts)
            start = end + 1
        if len(kept) != len(ends):
            pen = TTGlyphPen(None)
            for pts in kept:
                pen.moveTo(pts[0])
                for q in pts[1:]:
                    pen.lineTo(q)
                pen.closePath()
            glyf[name] = pen.glyph()
            glyf[name].recalcBounds(glyf)


MICRO = 2  # edges this short (units, in x and in y) are leftovers, not drawing


def _line_meet(p, a, q, b):
    """Where the line through p and a meets the line through q and b."""
    d1 = (a[0] - p[0], a[1] - p[1])
    d2 = (b[0] - q[0], b[1] - q[1])
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if den == 0:
        return None
    t = ((q[0] - p[0]) * d2[1] - (q[1] - p[1]) * d2[0]) / den
    return (p[0] + t * d1[0], p[1] + t * d1[1])


def _tidy_contour(pts: list) -> list:
    """Take out the steps and stubs of 1–2 units that the drawing operations
    (overlap removal, rounding to whole units) leave in an outline: points on
    a straight line, edges of 1–2 units between two longer ones (their ends
    become one point, where the longer edges meet), and jogs of 1–2 units
    between two parallel edges (the shorter edge moves onto the longer's
    line). Nothing moves by more than MICRO units."""
    changed = True
    while changed and len(pts) > 3:
        changed = False
        n = len(pts)
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            if a == b:  # a repeated point
                del pts[(i + 1) % n]
                changed = True
                break
            p = pts[i - 1]
            # a point on the straight line between its neighbours
            if (a[0] - p[0]) * (b[1] - a[1]) == (a[1] - p[1]) * (b[0] - a[0]) and (
                (a[0] - p[0]) * (b[0] - a[0]) + (a[1] - p[1]) * (b[1] - a[1]) > 0
            ):
                del pts[i]
                changed = True
                break
            if max(abs(b[0] - a[0]), abs(b[1] - a[1])) > MICRO or n <= 4:
                continue
            q = pts[(i + 2) % n]
            meet = _line_meet(p, a, q, b)
            if meet is not None and max(abs(meet[0] - a[0]), abs(meet[1] - a[1])) <= MICRO + 1:
                # a stub between two edges that meet at an angle
                pts[i] = (round(meet[0]), round(meet[1]))
                del pts[(i + 1) % n]
                changed = True
                break
            if meet is None:
                # a jog between two parallel edges: the shorter one moves
                # onto the line of the longer one
                before = abs(a[0] - p[0]) + abs(a[1] - p[1])
                after = abs(q[0] - b[0]) + abs(q[1] - b[1])
                dx, dy = b[0] - a[0], b[1] - a[1]
                if before >= after:  # move b and q by -(dx, dy)
                    pts[(i + 2) % n] = (q[0] - dx, q[1] - dy)
                    del pts[(i + 1) % n]
                else:  # move p and a by +(dx, dy)
                    pts[i - 1] = (p[0] + dx, p[1] + dy)
                    del pts[i]
                changed = True
                break
    return pts


def _tidy_outlines(font: TTFont):
    """_tidy_contour on every glyph drawn with lines only."""
    glyf = font["glyf"]
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.isComposite() or g.numberOfContours <= 0:
            continue
        coords, ends, flags = g.getCoordinates(glyf)
        if any(not f & 1 for f in flags):  # curves: not ours
            continue
        start, contours = 0, []
        for end in ends:
            contours.append([tuple(c) for c in coords[start : end + 1]])
            start = end + 1
        tidy = [_tidy_contour(list(c)) for c in contours]
        if tidy != contours:
            pen = TTGlyphPen(None)
            for pts in tidy:
                if len(pts) < 3:
                    continue
                pen.moveTo(pts[0])
                for q in pts[1:]:
                    pen.lineTo(q)
                pen.closePath()
            glyf[name] = pen.glyph()
            glyf[name].recalcBounds(glyf)


def _center_math_signs(font: TTFont):
    """Math signs share one width (that of +), centred."""
    glyf, hmtx, cmap = font["glyf"], font["hmtx"], font.getBestCmap()
    width = hmtx[cmap[ord("+")]][0]
    for ch in MATH_SIGNS:
        name = cmap.get(ord(ch))
        if not name:
            continue
        g = glyf[name]
        dx = round((width - hmtx[name][0]) / 2)
        if dx and g.numberOfContours > 0:
            g.coordinates.translate((dx, 0))
            g.recalcBounds(glyf)
        hmtx[name] = (width, getattr(g, "xMin", 0))


def _prune_unreachable_glyphs(font: TTFont):
    """Drop glyphs that no character reaches (Rajdhani leftovers: .null,
    nonmarkingreturn, commaaccent…)."""
    tags = font.keys()
    for tag in tags:
        font[tag]  # load every table before glyphs are removed from under them
    glyf, hmtx = font["glyf"], font["hmtx"]
    reach = {".notdef"} | set(font.getBestCmap().values())
    queue = list(reach)
    while queue:
        g = glyf[queue.pop()]
        if g.isComposite():
            for component in g.components:
                if component.glyphName not in reach:
                    reach.add(component.glyphName)
                    queue.append(component.glyphName)
    order = [n for n in font.getGlyphOrder() if n in reach]
    for name in set(font.getGlyphOrder()) - reach:
        del glyf.glyphs[name]
        del hmtx.metrics[name]
    if "GDEF" in font and font["GDEF"].table.GlyphClassDef:
        classes = font["GDEF"].table.GlyphClassDef.classDefs
        for name in list(classes):
            if name not in reach:
                del classes[name]
    font.setGlyphOrder(order)
    glyf.setGlyphOrder(order)


def _zero_width_glyphs_first(font: TTFont):
    """Mono: zero-width glyphs (combining marks) first, so every glyph after
    them shares one advance width and hhea.numberOfHMetrics stays small."""
    glyf, hmtx = font["glyf"], font["hmtx"]
    order = font.getGlyphOrder()
    zero = [n for n in order[1:] if hmtx[n][0] == 0]
    new = order[:1] + zero + [n for n in order[1:] if n not in zero]
    font.setGlyphOrder(new)
    glyf.setGlyphOrder(new)


def finish(font: TTFont, monospaced: bool, stem: float):
    """Clean up after the drawing. The order matters."""
    glyf = font["glyf"]
    if monospaced:
        # Mono serifs overlap their stems: merge them into one outline.
        removeOverlaps(font, [n for n in font.getGlyphOrder() if glyf[n].numberOfContours > 0])
    # Soft hyphen should stay invisible: leave U+00AD to the system.
    _remove_from_cmap(font, 0x00AD)
    _remove_zero_length_segments(font)
    _remove_specks(font)
    _tidy_outlines(font)
    # Every corner cut at exactly 45° (or a sharp corner where 45° cannot fit).
    square_chamfers(font, stem)
    if not monospaced:
        _center_math_signs(font)
    # U+0000 needs no glyph; U+F6C3 is a private-use leftover from Rajdhani
    # (commaaccent).
    _remove_from_cmap(font, 0x0000, 0xF6C3)
    cmap, hmtx = font.getBestCmap(), font["hmtx"]
    if 0x000D in cmap:  # CR gets the width of the space
        hmtx[cmap[0x000D]] = (hmtx[cmap[0x20]][0], 0)
    _prune_unreachable_glyphs(font)
    if monospaced:
        _zero_width_glyphs_first(font)
