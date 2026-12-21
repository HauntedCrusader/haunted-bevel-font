"""Combining accents (U+0300–0328) and the mark positioning that places
them.

Text can carry an accent as a separate character after its letter (ά as
α + U+0301, ä as a + U+0308). Most programs then use the precomposed letter
when the font has it; for the others the font needs the accent itself, a
zero-width mark, and a GPOS "mark" feature saying where it goes on each
letter. Hyperglot, for one, counts a language only if its accents exist on
their own too (Greek needs U+0301 and U+0308).

Each mark is the accent of a precomposed lowercase letter (the acute of á,
the cedilla of ç…), drawn over the space before the origin, as the Church
Slavonic marks already are, so that a program without mark positioning
still puts it roughly over the previous letter.

Anchors: every letter has one at its top centre, its bottom centre and its
bottom right; each mark has its anchor where its sample letter has it, so
it lands on any letter as it sits on á, ç, ą… (on a capital, lifted by the
capital's height, where the capital accents sit). i and j lose their dot under a mark above
(ccmp), as in every font with combining marks.
"""

import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib import TTFont

from .geometry import Shape, bbox, move, subtract
from .glyphs import GlyphReader, NewGlyphs

# combining mark: the precomposed letter its shape comes from
ABOVE = {
    0x0300: "à",
    0x0301: "á",
    0x0302: "â",
    0x0303: "ã",
    0x0304: "ā",
    0x0306: "ă",
    0x0307: "ė",
    0x0308: "ä",
    0x030A: "å",
    0x030B: "ő",
    0x030C: "č",
}
BELOW = {0x0326: "ș", 0x0327: "ç"}
OGONEK = {0x0328: "ą"}
MARKS = ABOVE | BELOW | OGONEK
# letters with a dot that a mark above replaces
DOTLESS = {"i": "ı", "j": "ȷ", "і": "ı", "ј": "ȷ"}


def add_combining_marks(font: TTFont) -> dict[int, tuple[float, float]]:
    """Add the zero-width combining marks (before the Mono is made, like
    every other accent). Returns each mark's anchor: where its sample letter
    has the anchor the letters get (top centre, bottom centre, or bottom
    right for the ogonek), in the mark's own coordinates, so a mark lands on
    any letter as it sits on its sample."""
    read = GlyphReader(font)
    new = NewGlyphs()
    anchors = {}
    for codepoint, sample in MARKS.items():
        base = unicodedata.normalize("NFD", sample)[0]
        letter = read.contours(base)
        # what the accent adds to the letter (the cedilla of ç and the ogonek
        # of ą are joined to it, so it is cut away, not picked out)
        accent = subtract(read.contours(sample), letter)
        shift = -read.advance(sample)
        new.add(f"uni{codepoint:04X}", move(accent, shift, 0), 0, codepoint)
        x, y = base_anchor(letter, codepoint)
        anchors[codepoint] = (x + shift, y)
    new.write(font)
    return anchors


def base_anchor(letter: Shape, codepoint: int) -> tuple[float, float]:
    """Where a letter takes this mark: top centre, bottom centre, or (ogonek)
    bottom right."""
    b = bbox(letter)
    if codepoint in ABOVE:
        return (b[0] + b[2]) / 2, b[3]
    if codepoint in BELOW:
        return (b[0] + b[2]) / 2, 0
    return b[2], 0


def _outline(font: TTFont, name: str) -> Shape:
    glyph = font["glyf"][name]
    if glyph.numberOfContours <= 0:
        return []
    coords, ends, _ = glyph.getCoordinates(font["glyf"])
    contours, start = [], 0
    for end in ends:
        contours.append([tuple(p) for p in coords[start : end + 1]])
        start = end + 1
    return contours


def mark_features(font: TTFont, mark_anchors: dict[int, tuple[float, float]]) -> str:
    """The feature code: GDEF classes, the marks' anchors, every letter's
    anchors, and the dotless i/j substitution."""
    cmap = font.getBestCmap()
    names = {cp: cmap[cp] for cp in MARKS if cp in cmap}
    classes = {**dict.fromkeys(ABOVE, "@TOP"), **dict.fromkeys(BELOW, "@BOTTOM")}
    classes |= dict.fromkeys(OGONEK, "@OGONEK")
    lines = [
        f"markClass {name} <anchor {round(mark_anchors[cp][0])} {round(mark_anchors[cp][1])}>"
        f" {classes[cp]};"
        for cp, name in names.items()
    ]

    marks = {n for u, n in cmap.items() if unicodedata.category(chr(u)) in ("Mn", "Me")}
    letters = sorted(
        {n for u, n in cmap.items() if unicodedata.category(chr(u)).startswith("L")} - marks
    )
    base_lines = []
    for name in letters:
        outline = _outline(font, name)
        if not outline:
            continue
        top, bottom, right = (base_anchor(outline, cp) for cp in (0x0301, 0x0327, 0x0328))
        base_lines.append(
            f"pos base {name} <anchor {round(top[0])} {round(top[1])}> mark @TOP"
            f" <anchor {round(bottom[0])} 0> mark @BOTTOM"
            f" <anchor {round(right[0])} 0> mark @OGONEK;"
        )

    bases = [n for n in font.getGlyphOrder() if font["hmtx"][n][0] > 0 and n not in marks]
    above = " ".join(names[cp] for cp in ABOVE if cp in names)
    dotted = [(cmap[ord(c)], cmap[ord(d)]) for c, d in DOTLESS.items() if ord(c) in cmap]
    ccmp = "\n".join(f"    sub {c}' [{above}] by {d};" for c, d in dotted)
    return "\n".join(
        [
            "languagesystem DFLT dflt;",
            "languagesystem latn dflt;",
            "languagesystem grek dflt;",
            "languagesystem cyrl dflt;",
            f"@BASES = [{' '.join(bases)}];",
            f"@MARKS = [{' '.join(sorted(marks))}];",
            "table GDEF {",
            "    GlyphClassDef @BASES, , @MARKS, ;",
            "} GDEF;",
            *lines,
            "feature mark {",
            *("    " + line for line in base_lines),
            "} mark;",
            "feature ccmp {",
            ccmp,
            "} ccmp;",
        ]
    )


def add_mark_positioning(font: TTFont, mark_anchors: dict[int, tuple[float, float]]):
    """GDEF, GPOS mark and GSUB ccmp, from the finished outlines (replaces
    any GDEF already there)."""
    for tag in ("GDEF", "GPOS", "GSUB"):
        if tag in font:
            del font[tag]
    addOpenTypeFeaturesFromString(font, mark_features(font, mark_anchors))
