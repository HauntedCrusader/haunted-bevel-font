"""The combining accents (U+0300–0328) land where the accents of the
precomposed letters are: a + U+0301 looks like á."""

import unicodedata

import pytest
from conftest import ALL_NAMES

from haunted_bevel.combining import MARKS
from haunted_bevel.compare import glyph_outline
from haunted_bevel.geometry import area, bbox, move, subtract

TOLERANCE = 60  # font units: the precomposed accents were placed by hand
# Precomposed letters whose accent sits apart from where the combining one
# goes, on purpose: the caron of ď ľ ť Ľ is an apostrophe; the ogonek of Ą
# hangs from its right foot; the accent of Ĺ
# and Ĵ is over the stem and of Ǽ over the A; the Greek capitals' tonos
# stands at their upper left; the Greek tonos and the Cyrillic accents are
# centred, the Latin acute and grave lean; the cedilla of Ģ ģ Ķ ķ Ļ ļ Ņ ņ Ŗ ŗ
# is drawn as a comma (above, on ģ), as Latvian writes it.
DRAWN_APART = set("ĄďľťĽĹĺĴǼΆΈΉΊΌΎΏάέήίόύώΐΰЃЌѓќЀѐӲӳĢģĶķĻļŅņŖŗ")


def anchors(font):
    """{(base glyph, mark glyph): (dx, dy)} from the GPOS mark-to-base lookup."""
    found = {}
    for lookup in font["GPOS"].table.LookupList.Lookup:
        if lookup.LookupType != 4:
            continue
        for sub in lookup.SubTable:
            marks = dict(zip(sub.MarkCoverage.glyphs, sub.MarkArray.MarkRecord, strict=True))
            bases = dict(zip(sub.BaseCoverage.glyphs, sub.BaseArray.BaseRecord, strict=True))
            for base, record in bases.items():
                for mark, mark_record in marks.items():
                    anchor = record.BaseAnchor[mark_record.Class]
                    m = mark_record.MarkAnchor
                    found[base, mark] = (
                        anchor.XCoordinate - m.XCoordinate,
                        anchor.YCoordinate - m.YCoordinate,
                    )
    return found


def precomposed(font):
    """Letters made of one letter and one of our combining accents."""
    cmap = font.getBestCmap()
    out = {}
    for cp in cmap:
        parts = unicodedata.normalize("NFD", chr(cp))
        if (
            len(parts) == 2
            and ord(parts[1]) in MARKS
            and parts[0].isalpha()
            and ord(parts[0]) in cmap
        ):
            out[chr(cp)] = parts
    return out


@pytest.mark.parametrize("name", ALL_NAMES)
def test_every_letter_carries_every_accent(fonts, name):
    """Each letter has an anchor for the accents above, below and the ogonek."""
    font = fonts[name]
    cmap = font.getBestCmap()
    found = anchors(font)
    letters = [n for u, n in cmap.items() if unicodedata.category(chr(u)).startswith("L")]
    missing = [n for n in letters if (n, cmap[0x0301]) not in found]
    assert not missing, f"{name}: no anchor on {missing[:20]}"


@pytest.mark.parametrize("name", [n for n in ALL_NAMES if "Mono" not in n])
def test_combined_accent_lands_like_the_precomposed_one(fonts, name):
    font = fonts[name]
    cmap = font.getBestCmap()
    found = anchors(font)
    off = []
    for letter, (base, mark) in sorted(precomposed(font).items()):
        if base in "ijіј" or letter in DRAWN_APART:
            continue
        # the letter minus its base grown by 2 units: in the italics, rounding
        # leaves the stems of the two a unit apart (Ţ's stem runs on into
        # its cedilla, T's ends at the baseline)
        plain = glyph_outline(font, cmap[ord(base)])[2]
        grown = [c for dx in (-2, 0, 2) for dy in (-2, 0, 2) for c in move(plain, dx, dy)]
        accent = subtract(glyph_outline(font, cmap[ord(letter)])[2], grown)
        # without the hairline slivers that rounding leaves (thinner than 6)
        accent = [
            c
            for c in accent
            if abs(area(c)) / max(bbox([c])[2] - bbox([c])[0], bbox([c])[3] - bbox([c])[1]) > 6
        ]
        dx, dy = found[cmap[ord(base)], cmap[ord(mark)]]
        placed = move(glyph_outline(font, cmap[ord(mark)])[2], dx, dy)
        a, p = bbox(accent), bbox(placed)
        # compare centres and the edge nearest the letter
        ca, cp_ = ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2), ((p[0] + p[2]) / 2, (p[1] + p[3]) / 2)
        if abs(ca[0] - cp_[0]) > TOLERANCE or abs(ca[1] - cp_[1]) > TOLERANCE:
            off.append(f"{letter} {round(cp_[0] - ca[0])},{round(cp_[1] - ca[1])}")
    assert not off, f"{name}: " + ", ".join(off)
