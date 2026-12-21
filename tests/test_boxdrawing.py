"""The Mono's box-drawing and block characters fill their cell and join:
the lines of one character meet those of the next, across and down."""

import unicodedata

import pytest
from conftest import ALL_NAMES

from haunted_bevel.boxdrawing import BLOCKS, BOX, DOUBLE
from haunted_bevel.compare import glyph_outline
from haunted_bevel.config import MONO_WIDTH
from haunted_bevel.geometry import bbox, crossings_h, crossings_v

MONO = [n for n in ALL_NAMES if "Mono" in n]


def outline(font, cp):
    return glyph_outline(font, font.getBestCmap()[cp])[2]


def cell(font):
    os2 = font["OS/2"]
    return 0, os2.sTypoDescender, MONO_WIDTH, os2.sTypoAscender


def spans(crossings):
    return [(round(a), round(b)) for a, b in zip(crossings[::2], crossings[1::2], strict=True)]


@pytest.mark.parametrize("name", MONO)
def test_box_and_blocks_stay_in_their_cell(fonts, name):
    font = fonts[name]
    x0, y0, x1, y1 = cell(font)
    off = []
    for cp in [*BOX, *BLOCKS]:
        b = bbox(outline(font, cp))
        if b[0] < x0 or b[1] < y0 or b[2] > x1 or b[3] > y1:
            off.append(f"{chr(cp)} ink {b}")
    assert not off, f"{name}: " + ", ".join(off)


@pytest.mark.parametrize("name", MONO)
def test_box_lines_meet_at_every_edge(fonts, name):
    """Where a line reaches an edge of the cell, it is a light, heavy or
    double line centred on the cell, the same in every character: so any
    two box characters side by side, or one under the other, join."""
    font = fonts[name]
    x0, y0, x1, y1 = cell(font)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def profiles(centre):
        light = (
            spans(crossings_h(outline(font, 0x2502), (y0 + y1) / 2))[0][1]
            - spans(crossings_h(outline(font, 0x2502), (y0 + y1) / 2))[0][0]
        )
        half, gap = light / 2, light
        return [
            [(round(centre - half), round(centre + half))],
            [(round(centre - light), round(centre + light))],
            [
                (round(centre - gap - half), round(centre - gap + half)),
                (round(centre + gap - half), round(centre + gap + half)),
            ],
        ]

    across, down = profiles(cy), profiles(cx)
    off = []
    for cp in BOX:
        n = unicodedata.name(chr(cp))
        if "DASH" in n or "DIAGONAL" in n:
            continue  # dashes stop short of the edges; diagonals meet at corners
        shape = outline(font, cp)
        edges = {
            "left": spans(crossings_v(shape, x0 + 0.5)),
            "right": spans(crossings_v(shape, x1 - 0.5)),
            "bottom": spans(crossings_h(shape, y0 + 0.5)),
            "top": spans(crossings_h(shape, y1 - 0.5)),
        }
        for edge, found in edges.items():
            allowed = across if edge in ("left", "right") else down
            if found and not any(
                len(found) == len(p)
                and all(
                    abs(a - c) <= 1 and abs(b - d) <= 1
                    for (a, b), (c, d) in zip(found, p, strict=True)
                )
                for p in allowed
            ):
                off.append(f"{chr(cp)} {edge} {found}")
    assert not off, f"{name}: " + ", ".join(off[:20])


@pytest.mark.parametrize("name", MONO)
def test_full_block_is_the_cell(fonts, name):
    font = fonts[name]
    assert tuple(round(v) for v in bbox(outline(font, 0x2588))) == cell(font)


def test_every_double_line_character_is_drawn():
    names = {
        cp
        for cp in BOX
        if "DOUBLE" in unicodedata.name(chr(cp)) and "DASH" not in unicodedata.name(chr(cp))
    }
    names |= {cp for cp in BOX if "SINGLE" in unicodedata.name(chr(cp))}
    assert names == set(DOUBLE)
