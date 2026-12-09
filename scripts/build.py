"""Build Haunted Bevel and Haunted Bevel Mono from Rajdhani.

    pip install -r requirements.txt
    python scripts/build.py

Reads sources/Rajdhani/*.woff2 and writes:
    fonts/ttf/HauntedBevel-*.ttf, fonts/ttf/HauntedBevelMono-*.ttf
    fonts/webfonts/*.woff2 and fonts/webfonts/haunted-bevel.css

Steps for every weight: remove Rajdhani's hinting, chamfer every rounded
corner (k = 0.5), redraw accents and punctuation with straight lines and 45°,
add the missing Latin characters, the Greek alphabet and Cyrillic,
drop Devanagari, (Mono only) make every glyph the same width, set names and
metadata, then autohint with ttfautohint.
"""
import io
import sys
from pathlib import Path

import ttfautohint
from fontTools.misc.timeTools import timestampFromString
from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).parent))
from chamfer import strip_hinting, chamfer, set_names, square_chamfers  # noqa: E402
from extend import add_western, add_greek, drop_devanagari  # noqa: E402
from cyrillic import add_cyrillic  # noqa: E402
from monospace import make_monospace  # noqa: E402
from marks import apply as redraw_marks  # noqa: E402

VERSION = "1.100"
RELEASED = "Wed Dec 09 00:00:00 2026"  # head.created/modified: same build, same bytes
YEAR = "2026"
REPO = "https://github.com/HauntedCrusader/haunted-bevel-font"
CHAMFER = 0.5        # half of every corner curve becomes the cut
MONO_WIDTH = 540     # advance width of every glyph in the Mono (units per em: 1000)
# Accents and punctuation, redrawn with straight lines and 45° only
MARKS = {"dots": "square", "comma": "wedge", "tilde": "sharp", "cedilla": "tail"}

FAMILIES = [
    # (family name, file prefix, monospaced?)
    ("Haunted Bevel", "HauntedBevel", False),
    ("Haunted Bevel Mono", "HauntedBevelMono", True),
]
WEIGHTS = {"Regular": 400, "Medium": 500, "SemiBold": 600, "Bold": 700}

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "sources" / "Rajdhani"
TTF = ROOT / "fonts" / "ttf"
WEB = ROOT / "fonts" / "webfonts"

COPYRIGHT = (f"Copyright 2014 Indian Type Foundry (Rajdhani, the original design). "
             f"Copyright {YEAR} Haunted Forge (Haunted Bevel).")
LICENSE = ("This Font Software is licensed under the SIL Open Font License, Version 1.1. "
           "This license is available with a FAQ at: https://openfontlicense.org")


def metadata(f, family, style):
    name = f["name"]
    ps = f"{family.replace(' ', '')}-{style}"
    # 7 = trademark: Rajdhani's ("Rajdhani is a trademark of Indian Type
    # Foundry") does not apply to Haunted Bevel, and there is no new one.
    for nid in (0, 3, 5, 7, 8, 9, 10, 11, 12, 13, 14):
        name.removeNames(nameID=nid)
    name.removeNames(platformID=1)  # old Mac name records

    def put(nid, text):
        name.setName(text, nid, 3, 1, 0x409)  # Windows/Unicode only (no Mac entries)

    put(0, COPYRIGHT)
    put(3, f"{VERSION};NONE;{ps}")
    put(5, f"Version {VERSION}")
    put(8, "Haunted Forge")
    put(9, "Satya Rajpurohit, Jyotish Sonowal (Rajdhani); Haunted Forge (Haunted Bevel)")
    put(10, "A sci-fi typeface with chamfered corners, derived from Rajdhani.")
    put(11, REPO)
    put(12, REPO)
    put(13, LICENSE)
    put(14, "https://openfontlicense.org")

    f["head"].fontRevision = float(VERSION)
    os2 = f["OS/2"]
    os2.achVendID = "NONE"
    os2.fsType = 0  # installable: the OFL allows embedding without restrictions
    os2.recalcUnicodeRanges(f)
    os2.recalcCodePageRanges(f)

    # Clipping metrics have to cover every glyph (the new ones included).
    glyf = f["glyf"]
    ymax = max(getattr(glyf[g], "yMax", 0) for g in f.getGlyphOrder())
    ymin = min(getattr(glyf[g], "yMin", 0) for g in f.getGlyphOrder())
    os2.usWinAscent = max(os2.usWinAscent, ymax)
    os2.usWinDescent = max(os2.usWinDescent, -ymin)


MATH = "+−=<>×÷±≠≈≤≥¬"


def stem_width(f):
    """Width of the stem of l (before the Mono adds serifs to it)."""
    from fontTools.pens.boundsPen import BoundsPen
    gs = f.getGlyphSet()
    bp = BoundsPen(gs)
    gs[f.getBestCmap()[ord("l")]].draw(bp)
    return bp.bounds[2] - bp.bounds[0]


def tidy(f, mono, stem):
    """Small fixes that font checkers (fontbakery) look for."""
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    glyf, hmtx, cmap = f["glyf"], f["hmtx"], f.getBestCmap()
    if mono:
        from fontTools.ttLib.removeOverlaps import removeOverlaps
        # Mono serifs overlap their stems: merge them into one outline.
        removeOverlaps(f, [n for n in f.getGlyphOrder() if glyf[n].numberOfContours > 0])
    # Soft hyphen should stay invisible: leave U+00AD to the system.
    for table in f["cmap"].tables:
        table.cmap.pop(0x00AD, None)
    # Zero-length segments (left behind by overlap removal).
    for name in f.getGlyphOrder():
        g = glyf[name]
        if g.isComposite() or g.numberOfContours <= 0:
            continue
        rec = RecordingPen()
        g.draw(rec, glyf)
        out, last = [], None
        for op, args in rec.value:
            if op == "lineTo" and args[0] == last:
                continue
            out.append((op, args))
            last = args[-1] if args else None
        if len(out) != len(rec.value):
            pen = TTGlyphPen(None)
            for op, args in out:
                getattr(pen, op)(*args)
            glyf[name] = pen.glyph()
            glyf[name].recalcBounds(glyf)
    # Every corner cut at exactly 45° (or a sharp corner where 45° cannot fit).
    square_chamfers(f, stem)
    # Math signs share one width (that of +), centred.
    if not mono:
        width = hmtx[cmap[ord("+")]][0]
        for ch in MATH:
            name = cmap.get(ord(ch))
            if not name:
                continue
            g = glyf[name]
            adv = hmtx[name][0]
            dx = round((width - adv) / 2)
            if dx and g.numberOfContours > 0:
                g.coordinates.translate((dx, 0))
                g.recalcBounds(glyf)
            hmtx[name] = (width, getattr(g, "xMin", 0))
    # U+0000 needs no glyph; U+F6C3 is a private-use leftover from Rajdhani
    # (commaaccent); CR gets the width of the space.
    for table in f["cmap"].tables:
        table.cmap.pop(0x0000, None)
        table.cmap.pop(0xF6C3, None)
    cmap = f.getBestCmap()
    if 0x000D in cmap:
        hmtx[cmap[0x000D]] = (hmtx[cmap[0x20]][0], 0)
    # Drop glyphs nothing can reach (Rajdhani leftovers: .null,
    # nonmarkingreturn, commaaccent…).
    for tag in f.keys():
        f[tag]
    reach = {".notdef"} | set(cmap.values())
    todo = list(reach)
    while todo:
        g = glyf[todo.pop()]
        if g.isComposite():
            for c in g.components:
                if c.glyphName not in reach:
                    reach.add(c.glyphName)
                    todo.append(c.glyphName)
    order = [n for n in f.getGlyphOrder() if n in reach]
    for n in set(f.getGlyphOrder()) - reach:
        del glyf.glyphs[n]
        del hmtx.metrics[n]
    if "GDEF" in f and f["GDEF"].table.GlyphClassDef:
        defs = f["GDEF"].table.GlyphClassDef.classDefs
        for n in list(defs):
            if n not in reach:
                del defs[n]
    f.setGlyphOrder(order)
    glyf.setGlyphOrder(order)
    if mono:
        # Zero-width glyphs first, so every glyph after them shares one
        # advance width (hhea.numberOfHMetrics stays minimal).
        order = f.getGlyphOrder()
        zero = [n for n in order[1:] if hmtx[n][0] == 0]
        new = order[:1] + zero + [n for n in order[1:] if n not in zero]
        f.setGlyphOrder(new)
        glyf.setGlyphOrder(new)


def gdef(f):
    """Mark the combining signs (Church Slavonic titlo, breathings…) as marks,
    everything else as base glyphs, so layout engines treat them right."""
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables import otTables
    import unicodedata
    cmap = f.getBestCmap()
    marcas = {n for u, n in cmap.items() if unicodedata.category(chr(u)) in ("Mn", "Me")}
    classes = {}
    for n in f.getGlyphOrder():
        if n in marcas: classes[n] = 3
        elif f["hmtx"][n][0] > 0: classes[n] = 1
    t = newTable("GDEF"); t.table = otTables.GDEF(); t.table.Version = 0x00010000
    gcd = otTables.GlyphClassDef(); gcd.classDefs = classes
    t.table.GlyphClassDef = gcd
    for a in ("AttachList", "LigCaretList", "MarkAttachClassDef"):
        setattr(t.table, a, None)
    f["GDEF"] = t


def build(family, prefix, mono, style):
    f = TTFont(SOURCES / f"Rajdhani-{style}.woff2", recalcTimestamp=False)
    f.flavor = None
    strip_hinting(f)
    chamfer(f, CHAMFER)
    redraw_marks(f, MARKS)
    add_western(f)
    add_greek(f)
    add_cyrillic(f)
    drop_devanagari(f)
    stem = stem_width(f)
    if mono:
        make_monospace(f, MONO_WIDTH)
    else:
        f["OS/2"].recalcAvgCharWidth(f)
    tidy(f, mono, stem)
    gdef(f)
    set_names(f, family, style)
    metadata(f, family, style)

    raw = io.BytesIO()
    f.save(raw)
    hinted = ttfautohint.ttfautohint(
        in_buffer=raw.getvalue(),
        default_script="latn",
        fallback_script="latn",
        windows_compatibility=True,
        no_info=True,
    )
    out = TTFont(io.BytesIO(hinted), recalcTimestamp=False)
    out["head"].created = out["head"].modified = timestampFromString(RELEASED)
    ttf = TTF / f"{prefix}-{style}.ttf"
    out.save(ttf)
    out.flavor = "woff2"
    out.save(WEB / f"{prefix}-{style}.woff2")
    print(f"  {ttf.relative_to(ROOT)}")


def css():
    lines = [
        "/* Haunted Bevel — https://github.com/HauntedCrusader/haunted-bevel-font",
        "   SIL Open Font License 1.1. Copy this file next to the .woff2 files. */",
        "",
    ]
    for family, prefix, _ in FAMILIES:
        for style, weight in WEIGHTS.items():
            lines += [
                "@font-face {",
                f'  font-family: "{family}";',
                f'  src: url("{prefix}-{style}.woff2") format("woff2");',
                f"  font-weight: {weight};",
                "  font-style: normal;",
                "  font-display: swap;",
                "}",
                "",
            ]
    (WEB / "haunted-bevel.css").write_text("\n".join(lines), encoding="utf-8")


def same_clipping(prefix):
    """usWinAscent/Descent must be the same in every weight and cover the
    tallest glyph of the family (the Bold's accents reach highest)."""
    fonts = {st: TTFont(TTF / f"{prefix}-{st}.ttf", recalcTimestamp=False) for st in WEIGHTS}
    up = max(max(f["OS/2"].usWinAscent, f["head"].yMax) for f in fonts.values())
    down = max(max(f["OS/2"].usWinDescent, -f["head"].yMin) for f in fonts.values())
    for st, f in fonts.items():
        f["OS/2"].usWinAscent, f["OS/2"].usWinDescent = up, down
        f.save(TTF / f"{prefix}-{st}.ttf")
        f.flavor = "woff2"
        f.save(WEB / f"{prefix}-{st}.woff2")


def main():
    TTF.mkdir(parents=True, exist_ok=True)
    WEB.mkdir(parents=True, exist_ok=True)
    for family, prefix, mono in FAMILIES:
        print(family)
        for style in WEIGHTS:
            build(family, prefix, mono, style)
        same_clipping(prefix)
    css()
    print("  fonts/webfonts/haunted-bevel.css")


if __name__ == "__main__":
    main()
