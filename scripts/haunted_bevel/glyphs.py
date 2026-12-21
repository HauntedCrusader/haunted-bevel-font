"""Reading glyph outlines from a font and writing new glyphs into it."""

from functools import cached_property

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.removeOverlaps import removeOverlaps

from .geometry import Contour, Shape, bbox


def contours_from_recording(recording: list) -> Shape:
    """Turn a recording pen's value into polygons. Quadratic off-curve points
    are kept as plain points (after chamfering there are none left, except in
    the all-curve contours that the chamfer pass replaces)."""
    shape, cur = [], None
    for operator, args in recording:
        if operator == "moveTo":
            cur = [args[0]]
        elif operator == "lineTo":
            cur.append(args[0])
        elif operator == "qCurveTo":
            cur.extend(p for p in args if p is not None)
        elif operator in ("closePath", "endPath"):
            if cur and len(cur) > 2:
                if cur[0] == cur[-1]:
                    cur.pop()
                shape.append(cur)
            cur = None
    return shape


def glyph_contours(glyph_set, name: str) -> Shape:
    """The outline of a glyph (components decomposed) as polygons."""
    recording = DecomposingRecordingPen(glyph_set)
    glyph_set[name].draw(recording)
    return contours_from_recording(recording.value)


def contour_key(contour: Contour) -> tuple[int, ...]:
    """Identify a contour by its box, rounded, because the start point and
    rounding of the same contour can differ between two glyphs."""
    return tuple(round(v / 3) for v in bbox([contour]))


def extra_contours(accented: Shape, plain: Shape) -> Shape:
    """The contours of `accented` that are not in `plain`: the accent of a
    precomposed letter, given the letter without it."""
    plain_keys = {contour_key(c) for c in plain}
    return [c for c in accented if contour_key(c) not in plain_keys]


class GlyphReader:
    """Read-only view of a font's glyphs by character, as polygons.

    It reads the glyph set as it was when the reader was made: glyphs added
    afterwards are not seen.
    """

    def __init__(self, font: TTFont):
        self.font = font
        self.glyph_set = font.getGlyphSet()
        self.cmap = font.getBestCmap()
        self.hmtx = font["hmtx"]
        self.cap_height = font["OS/2"].sCapHeight
        self.x_height = font["OS/2"].sxHeight

    def name(self, ch: str) -> str:
        return self.cmap[ord(ch)]

    def contours(self, ch: str) -> Shape:
        return glyph_contours(self.glyph_set, self.name(ch))

    def contours_of(self, codepoint: int) -> Shape:
        return glyph_contours(self.glyph_set, self.cmap[codepoint])

    def advance(self, ch: str) -> int:
        return self.hmtx[self.name(ch)][0]

    def advance_of(self, codepoint: int) -> int:
        return self.hmtx[self.cmap[codepoint]][0]

    def lsb(self, ch: str) -> float:
        """Left sidebearing: from the origin to the ink."""
        return bbox(self.contours(ch))[0]

    def rsb(self, ch: str) -> float:
        """Right sidebearing: from the ink to the advance width."""
        return self.advance(ch) - bbox(self.contours(ch))[2]

    def ink_width(self, ch: str) -> float:
        b = bbox(self.contours(ch))
        return b[2] - b[0]

    @cached_property
    def stem(self) -> float:
        """Width of a vertical stem: the ink width of l."""
        return self.ink_width("l")

    @cached_property
    def ascender(self) -> float:
        """Top of l."""
        return bbox(self.contours("l"))[3]

    @cached_property
    def descender(self) -> float:
        """Bottom of p (negative)."""
        return bbox(self.contours("p"))[1]


class NewGlyphs:
    """Collects new glyphs and character mappings, then writes them all at once."""

    def __init__(self):
        self.outlines: dict[str, tuple[Shape, int]] = {}  # name -> (shape, advance)
        self.cmap: dict[int, str] = {}

    def __len__(self):
        return len(self.outlines)

    def add(self, name: str, shape: Shape, advance: int, codepoint: int | None = None):
        self.outlines[name] = (shape, advance)
        if codepoint is not None:
            self.cmap[codepoint] = name

    def map(self, codepoint: int, name: str):
        """Point a character at a glyph (new or existing)."""
        self.cmap[codepoint] = name

    def write(self, font: TTFont):
        """Add the glyphs (overlaps removed, coordinates rounded) and the mappings."""
        glyf, hmtx = font["glyf"], font["hmtx"]
        order = list(font.getGlyphOrder())
        for name, (shape, _) in self.outlines.items():
            pen = TTGlyphPen(None)
            for c in shape:
                pen.moveTo((round(c[0][0]), round(c[0][1])))
                for x, y in c[1:]:
                    pen.lineTo((round(x), round(y)))
                pen.closePath()
            if name not in order:
                order.append(name)
            glyf.glyphs[name] = pen.glyph()
        font.setGlyphOrder(order)
        glyf.setGlyphOrder(order)
        for name, (_, advance) in self.outlines.items():
            glyf[name].recalcBounds(glyf)
            hmtx[name] = (advance, glyf[name].xMin)
        removeOverlaps(font, list(self.outlines))
        for name in self.outlines:
            glyf[name].recalcBounds(glyf)
            hmtx[name] = (hmtx[name][0], getattr(glyf[name], "xMin", 0))
        for table in font["cmap"].tables:
            if table.isUnicode():
                for codepoint, name in self.cmap.items():
                    if table.format == 4 and codepoint > 0xFFFF:
                        continue
                    table.cmap[codepoint] = name
