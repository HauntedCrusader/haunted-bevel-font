"""The build, from a Rajdhani weight to the finished TTF and WOFF2."""

import io
from pathlib import Path

import ttfautohint
from fontTools.misc.timeTools import timestampFromString
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

from . import latin
from .boxdrawing import add_box_drawing
from .chamfer import chamfer_outlines
from .combining import add_combining_marks, add_mark_positioning
from .config import (
    CHAMFER,
    FAMILIES,
    MONO_WIDTH,
    RELEASED,
    SOURCES,
    STYLES,
    WEIGHTS,
    Family,
    file_name,
    style_name,
)
from .cyrillic import add_cyrillic
from .finishing import drop_devanagari, finish, strip_hinting
from .greek import add_greek
from .italic import slant
from .marks import redraw_marks
from .monospace import make_monospace
from .naming import add_stat, set_metadata, set_style_names

CSS_FILE = "haunted-bevel.css"


def stem_width(font: TTFont) -> float:
    """Width of the stem of l (measured before the Mono adds serifs to it)."""
    glyph_set = font.getGlyphSet()
    pen = BoundsPen(glyph_set)
    glyph_set[font.getBestCmap()[ord("l")]].draw(pen)
    return pen.bounds[2] - pen.bounds[0]


def draw(family: Family, style: str) -> TTFont:
    """Every drawing step for one weight of one family, before hinting."""
    font = TTFont(SOURCES / f"Rajdhani-{style}.woff2", recalcTimestamp=False)
    font.flavor = None
    strip_hinting(font)
    chamfer_outlines(font, CHAMFER)
    # Accents first: the new letters below copy their accents from á, ä, Ê…
    redraw_marks(font)
    latin.add_latin(font)
    mark_anchors = add_combining_marks(font)
    add_greek(font)
    add_cyrillic(font)
    drop_devanagari(font)
    stem = stem_width(font)
    if family.monospaced:
        make_monospace(font, MONO_WIDTH)
        add_box_drawing(font, MONO_WIDTH)
    else:
        font["OS/2"].recalcAvgCharWidth(font)
    finish(font, family.monospaced, stem)
    add_mark_positioning(font, mark_anchors)
    set_style_names(font, family.name, style)
    set_metadata(font, family.name, style)
    add_stat(font, style)
    return font


def italic_of(upright: TTFont, family: Family, weight: str) -> TTFont:
    """The italic of a drawn (not yet hinted) upright font: a slanted copy."""
    raw = io.BytesIO()
    upright.save(raw)
    font = TTFont(io.BytesIO(raw.getvalue()), recalcTimestamp=False)
    slant(font)
    set_style_names(font, family.name, weight, italic=True)
    set_metadata(font, family.name, style_name(weight, italic=True))
    add_stat(font, weight, italic=True)
    return font


def hint(font: TTFont) -> TTFont:
    """Autohint with ttfautohint and stamp the release date."""
    raw = io.BytesIO()
    font.save(raw)
    hinted = ttfautohint.ttfautohint(
        in_buffer=raw.getvalue(),
        default_script="latn",
        fallback_script="latn",
        windows_compatibility=True,
        no_info=True,
    )
    out = TTFont(io.BytesIO(hinted), recalcTimestamp=False)
    out["head"].created = out["head"].modified = timestampFromString(RELEASED)
    return out


def save(font: TTFont, ttf: Path, woff2: Path):
    font.save(ttf)
    font.flavor = "woff2"
    font.save(woff2)


def unify_clipping(family: Family, ttf_dir: Path, web_dir: Path):
    """usWinAscent/Descent must be the same in every weight and style and
    cover the tallest glyph of the family (the Bold's accents reach highest)."""
    paths = {(w, i): ttf_dir / file_name(family, w, i, ".ttf") for w, i in STYLES}
    fonts = {style: TTFont(path, recalcTimestamp=False) for style, path in paths.items()}
    ascent = max(max(f["OS/2"].usWinAscent, f["head"].yMax) for f in fonts.values())
    descent = max(max(f["OS/2"].usWinDescent, -f["head"].yMin) for f in fonts.values())
    for (weight, italic), font in fonts.items():
        font["OS/2"].usWinAscent, font["OS/2"].usWinDescent = ascent, descent
        save(font, paths[weight, italic], web_dir / file_name(family, weight, italic, ".woff2"))


def css() -> str:
    """@font-face rules for every family, weight and style."""
    lines = [
        "/* Haunted Bevel — https://github.com/HauntedCrusader/haunted-bevel-font",
        "   SIL Open Font License 1.1. Copy this file next to the .woff2 files. */",
        "",
    ]
    for family in FAMILIES:
        for weight, italic in STYLES:
            lines += [
                "@font-face {",
                f'  font-family: "{family.name}";',
                f'  src: url("{file_name(family, weight, italic, ".woff2")}") format("woff2");',
                f"  font-weight: {WEIGHTS[weight]};",
                f"  font-style: {'italic' if italic else 'normal'};",
                "  font-display: swap;",
                "}",
                "",
            ]
    return "\n".join(lines)


def build_all(out: Path, log=print):
    """Build every family, weight and style into out/ttf/ and out/webfonts/."""
    ttf_dir, web_dir = out / "ttf", out / "webfonts"
    ttf_dir.mkdir(parents=True, exist_ok=True)
    web_dir.mkdir(parents=True, exist_ok=True)
    for family in FAMILIES:
        log(family.name)
        for weight in WEIGHTS:
            upright = draw(family, weight)
            for italic, font in ((False, upright), (True, italic_of(upright, family, weight))):
                ttf = ttf_dir / file_name(family, weight, italic, ".ttf")
                save(hint(font), ttf, web_dir / file_name(family, weight, italic, ".woff2"))
                log(f"  {ttf.name}")
        unify_clipping(family, ttf_dir, web_dir)
    (web_dir / CSS_FILE).write_text(css(), encoding="utf-8")
    log(f"  {CSS_FILE}")
