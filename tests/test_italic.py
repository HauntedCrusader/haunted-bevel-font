"""The italics are the upright fonts slanted, and say so in their tables."""

import math

import pytest
from conftest import ITALIC_NAMES, TTF_NAMES

from haunted_bevel.boxdrawing import RANGES
from haunted_bevel.compare import describe, glyph_outline
from haunted_bevel.config import ITALIC_ANGLE

PAIRS = list(zip(ITALIC_NAMES, TTF_NAMES, strict=True))


@pytest.mark.parametrize(("italic", "upright"), PAIRS)
def test_italic_is_the_upright_slanted(fonts, italic, upright):
    """Same characters, same advances, and every outline is the upright one
    slanted by ITALIC_ANGLE around half the x-height (±1 for rounding; the
    hinting step does not move points). The Mono's box-drawing and block
    characters are not slanted, so they still join from row to row."""
    it, up = fonts[italic], fonts[upright]
    assert it.getBestCmap().keys() == up.getBestCmap().keys(), f"{italic}: other characters"
    tangent = math.tan(math.radians(ITALIC_ANGLE))
    pivot = up["OS/2"].sxHeight / 2
    off = []
    for cp, name in sorted(up.getBestCmap().items()):
        up_advance, _, up_contours = glyph_outline(up, name)
        it_advance, _, it_contours = glyph_outline(it, it.getBestCmap()[cp])
        k = 0 if any(cp in block for block in RANGES) else tangent  # box drawing stays upright
        slanted = [[(x + (y - pivot) * k, y) for x, y in c] for c in up_contours]
        same = it_advance == up_advance and len(it_contours) == len(slanted)
        same = same and all(
            len(a) == len(b)
            and all(abs(p[0] - q[0]) <= 1 and p[1] == q[1] for p, q in zip(a, b, strict=True))
            for a, b in zip(it_contours, slanted, strict=True)
        )
        if not same:
            off.append(describe(cp))
    assert not off, f"{italic}: not the upright slanted: {', '.join(off[:20])}"


@pytest.mark.parametrize(("italic", "upright"), PAIRS)
def test_italic_says_it_is_italic(fonts, italic, upright):
    it, up = fonts[italic], fonts[upright]
    assert it["post"].italicAngle == -ITALIC_ANGLE and up["post"].italicAngle == 0
    assert it["OS/2"].fsSelection & 1 and not it["OS/2"].fsSelection & (1 << 6)
    assert not up["OS/2"].fsSelection & 1
    assert it["head"].macStyle & 2 and not up["head"].macStyle & 2
    rise, run = it["hhea"].caretSlopeRise, it["hhea"].caretSlopeRun
    assert abs(math.degrees(math.atan2(run, rise)) - ITALIC_ANGLE) < 0.1
    # same bold flag as the upright: Bold Italic is the bold of Italic
    assert (it["OS/2"].fsSelection & (1 << 5)) == (up["OS/2"].fsSelection & (1 << 5))
    names = it["name"]
    assert names.getDebugName(6) == up["name"].getDebugName(6).replace("-Regular", "-") + "Italic"
    assert "Italic" in (names.getDebugName(17) or names.getDebugName(2))
    assert names.getDebugName(1) == up["name"].getDebugName(1)
