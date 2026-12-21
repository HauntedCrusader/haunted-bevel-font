"""The italics: each upright font slanted by ITALIC_ANGLE.

The letters are the upright ones, leaning to the right; nothing is redrawn.
The Mono's box-drawing and block characters stay upright, as in other
italic monospaced fonts: slanted, they would not join from row to row.
The slant turns around half the x-height, so a slanted letter keeps its
place between its neighbours. A 45° corner cut is no longer 45° once slanted,
but it still cuts its (now 80° or 100°) corner evenly on both sides, which is
what the rule is about.
"""

import math

from fontTools.ttLib import TTFont

from .boxdrawing import RANGES
from .config import ITALIC_ANGLE

FS_SELECTION_ITALIC = 1 << 0
FS_SELECTION_REGULAR = 1 << 6
MAC_STYLE_ITALIC = 1 << 1


def slant(font: TTFont):
    """Slant every outline (in place) and mark the font as italic."""
    tangent = math.tan(math.radians(ITALIC_ANGLE))
    pivot = font["OS/2"].sxHeight / 2
    glyf, hmtx = font["glyf"], font["hmtx"]
    # box-drawing and block characters stay upright, or their lines would no
    # longer meet from one row of text to the next
    upright = {n for u, n in font.getBestCmap().items() if any(u in r for r in RANGES)}
    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if glyph.numberOfContours <= 0 or name in upright:
            continue
        coords, _, _ = glyph.getCoordinates(glyf)
        for k, (x, y) in enumerate(coords):
            coords[k] = (round(x + (y - pivot) * tangent), y)
        glyph.recalcBounds(glyf)
        hmtx[name] = (hmtx[name][0], glyph.xMin)  # the side bearing follows the ink
    _slant_anchors(font, tangent, pivot)
    font["post"].italicAngle = -float(ITALIC_ANGLE)
    upm = font["head"].unitsPerEm
    font["hhea"].caretSlopeRise = upm
    font["hhea"].caretSlopeRun = round(upm * tangent)
    font["hhea"].caretOffset = 0
    os2 = font["OS/2"]
    os2.fsSelection = (os2.fsSelection | FS_SELECTION_ITALIC) & ~FS_SELECTION_REGULAR
    font["head"].macStyle |= MAC_STYLE_ITALIC


def _slant_anchors(font: TTFont, tangent: float, pivot: float):
    """Move the mark anchors with the outlines they belong to."""
    if "GPOS" not in font:
        return
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            if lookup.LookupType != 4:  # mark-to-base
                continue
            anchors = [r.MarkAnchor for r in sub.MarkArray.MarkRecord]
            anchors += [a for r in sub.BaseArray.BaseRecord for a in r.BaseAnchor if a]
            for anchor in anchors:
                anchor.XCoordinate = round(
                    anchor.XCoordinate + (anchor.YCoordinate - pivot) * tangent
                )
