"""Rules of the design, checked on a fresh build of the upright fonts (the
italics are these, slanted: see test_italic.py). Each test names the
letters that break its rule (and the font), so a failure says which letter
and why.
"""

import unicodedata

import pathops
import pytest
from conftest import ALL_NAMES, TTF_NAMES
from fontTools.pens.areaPen import AreaPen

from haunted_bevel.boxdrawing import RANGES as BOX_RANGES
from haunted_bevel.compare import describe, glyph_outline
from haunted_bevel.cyrillic.alphabet import codepoint, load_letters
from haunted_bevel.finishing import SPECK
from haunted_bevel.geometry import area, bbox, crossings_h, union

LETTERS = load_letters()


def outline(font, ch):
    return glyph_outline(font, font.getBestCmap()[ord(ch)])[2]


def top(font, ch):
    return bbox(outline(font, ch))[3]


PROPORTIONAL = [n for n in TTF_NAMES if "Mono" not in n]
MONO = [n for n in TTF_NAMES if "Mono" in n]

# Letters that leave the rule on purpose, and why.
TALLER_BY_DESIGN = {
    "Ґ": "the upturn rises above the cap height",
    "ґ": "the upturn rises above the x-height",
    "Ѿ": "the small т stands above the letter",
    "ѿ": "the small т stands above the letter",
}


def proportional_of(name):
    """The proportional font of the same weight as a Mono font."""
    return name.replace("Mono", "-").replace("--", "-")


# Problems found and not fixed yet: (font, letter) -> (what is wrong, a test
# that is true while it is still wrong). The rule tests let these through;
# test_known_problem_is_still_there fails once one is fixed, so the entry is
# removed with the fix.
KNOWN_PROBLEMS: dict = {}


def check(problems: list[str], font_name: str):
    """Fail with the problems, except known ones (and fail if one is fixed)."""
    known = {k[1] for k in KNOWN_PROBLEMS if k[0] == font_name}
    found = {p.split(" ")[0]: p for p in problems}
    new = [p for letter, p in found.items() if letter not in known]
    assert not new, f"{font_name}:\n  " + "\n  ".join(new)


# ---------- every font ----------


@pytest.mark.parametrize("name", TTF_NAMES)
def test_no_outline_crosses_itself(fonts, name):
    """A self-crossing outline renders with holes or blobs."""
    font = fonts[name]
    glyf = font["glyf"]
    crossed = []
    for cp, glyph_name in sorted(font.getBestCmap().items()):
        glyph = glyf[glyph_name]
        if glyph.numberOfContours <= 0:
            continue
        before, after = AreaPen(), AreaPen()
        glyph.draw(before, glyf)
        path = pathops.Path()
        glyph.draw(path.getPen(), glyf)
        pathops.simplify(path, clockwise=True).draw(after)
        if abs(abs(before.value) - abs(after.value)) > 3:
            crossed.append(f"{describe(cp)} crosses itself")
    check(crossed, name)


def counters(font, ch) -> int:
    """How many closed counters the letter's merged outline has."""
    return sum(1 for c in union([list(c) for c in outline(font, ch)]) if area(c) > 0)


REGULAR = "HauntedBevel-Regular.ttf"  # every other font is compared with it


@pytest.mark.parametrize("name", [n for n in TTF_NAMES if n != REGULAR])
def test_every_weight_keeps_the_counters(fonts, name):
    """A letter or figure has as many counters in every weight (and in the
    Mono) as in the Regular: thickening must not close an opening (э є read
    as в, ³ as 8, Ώ shut at the feet) nor cut a counter in two."""
    font, regular = fonts[name], fonts[REGULAR]
    off = []
    for cp in sorted(regular.getBestCmap()):
        ch = chr(cp)
        if unicodedata.category(ch)[0] not in "LN" or cp not in font.getBestCmap():
            continue
        n, expected = counters(font, ch), counters(regular, ch)
        if n != expected:
            off.append(f"{ch} {n} counters, {expected} in the Regular")
    check(off, name)


@pytest.mark.parametrize("name", TTF_NAMES)
def test_no_specks(fonts, name):
    """No contour is a speck left by overlap removal (a point, a sliver)."""
    font = fonts[name]
    off = []
    for cp, glyph in sorted(font.getBestCmap().items()):
        for c in glyph_outline(font, glyph)[2]:
            if abs(area(list(c))) < SPECK:
                off.append(f"{chr(cp)} contour of {abs(area(list(c))):.0f} units²")
    check(off, name)


@pytest.mark.parametrize("name", TTF_NAMES)
def test_only_combining_marks_have_no_width(fonts, name):
    font = fonts[name]
    wrong = []
    for cp, glyph_name in sorted(font.getBestCmap().items()):
        mark = unicodedata.category(chr(cp)) in ("Mn", "Me")
        advance = font["hmtx"][glyph_name][0]
        if mark != (advance == 0) and cp not in (0x00AD, 0x200B, 0xFEFF):
            wrong.append(f"{describe(cp)} has advance {advance}")
    check(wrong, name)


@pytest.mark.parametrize("name", TTF_NAMES)
def test_dots_are_square(fonts, name):
    """The period and the dot of i are squares (Haunted Bevel's dots)."""
    font = fonts[name]
    period = bbox(outline(font, "."))
    i_dot = bbox([max(outline(font, "i"), key=lambda c: bbox([c])[1])])
    for label, b in (("the period", period), ("the dot of i", i_dot)):
        w, h = b[2] - b[0], b[3] - b[1]
        assert abs(w - h) <= 2, f"{name}: {label} is {w} × {h}"


@pytest.mark.parametrize("name", TTF_NAMES)
def test_comma_is_a_45_degree_bar(fonts, name):
    (comma,) = outline(fonts[name], ",")
    slanted = [
        (p, q)
        for p, q in zip(comma, comma[1:] + comma[:1], strict=True)
        if p[0] != q[0] and p[1] != q[1]
    ]
    assert slanted, f"{name}: the comma has no slanted edge"
    for p, q in slanted:
        dx, dy = abs(q[0] - p[0]), abs(q[1] - p[1])
        assert abs(dx - dy) <= 2, f"{name}: comma edge {p}→{q} is not 45°"


@pytest.mark.parametrize("name", TTF_NAMES)
def test_superiors_reach_the_cap_height(fonts, name):
    font = fonts[name]
    cap = font["OS/2"].sCapHeight
    off = [f"{ch} top {top(font, ch)}" for ch in "⁰¹²³⁴⁵⁶⁷⁸⁹ªº" if abs(top(font, ch) - cap) > 2]
    check(off, name)


@pytest.mark.parametrize("name", TTF_NAMES)
def test_kra_and_kappa_are_k_at_the_x_height(fonts, name):
    """ĸ and κ are a K drawn down to the x-height: on the baseline, up to the
    x-height, no higher and no lower."""
    font = fonts[name]
    xh = font["OS/2"].sxHeight
    for ch in "ĸκ":
        _, bottom, _, top_ = bbox(outline(font, ch))
        assert abs(bottom) <= 2 and abs(top_ - xh) <= 2, (
            f"{name}: {ch} goes from {bottom} to {top_}, not from 0 to {xh}"
        )


@pytest.mark.parametrize("name", ALL_NAMES)
def test_side_bearing_is_xmin(fonts, name):
    """Every glyph's left side bearing is its xMin, so its coordinates are
    where it is seen (a program that ignores one of them draws it in the
    same place)."""
    font = fonts[name]
    glyf, hmtx = font["glyf"], font["hmtx"]
    off = [
        f"{glyph} lsb {hmtx[glyph][1]}, xMin {glyf[glyph].xMin}"
        for glyph in font.getGlyphOrder()
        if glyf[glyph].numberOfContours > 0 and hmtx[glyph][1] != glyf[glyph].xMin
    ]
    assert not off, f"{name}:\n  " + "\n  ".join(off)


@pytest.mark.parametrize("name", TTF_NAMES)
def test_letters_and_signs_sit_on_their_lines(fonts, name):
    """No letter, digit, symbol or punctuation stops 1 to 12 units past the
    cap height or the x-height, or past the baseline: that is a slip, not a
    design. (Math signs and arrows sit on the math axis, not on these lines.)"""
    font = fonts[name]
    cap, xh = font["OS/2"].sCapHeight, font["OS/2"].sxHeight
    off = []
    for cp in sorted(font.getBestCmap()):
        ch = chr(cp)
        if unicodedata.category(ch)[0] not in "LNPS" or unicodedata.category(ch) == "Sm":
            continue
        if 0x2190 <= cp < 0x2200 or any(cp in block for block in BOX_RANGES):
            continue  # arrows sit on the math axis; box drawing fills the line
        if ch in LINES_BY_DESIGN or not outline(font, ch):
            continue
        _, bottom, _, top_ = bbox(outline(font, ch))
        for line, label in ((cap, "cap height"), (xh, "x-height")):
            if line < top_ <= line + 12:
                off.append(f"{ch} top {top_}, {top_ - line} above the {label}")
        if -12 <= bottom < 0:
            off.append(f"{ch} bottom {bottom}, below the baseline")
    check(off, name)


LINES_BY_DESIGN = {
    "ѽ": "the titlo over the omega happens to end 3 units above the cap height",
}

DOTLESS = {"i": "ı", "і": "ı", "j": "ȷ"}
ASCENDERS = set("bdfhklt")  # accents beside or above an ascender sit elsewhere
ACCENTS_ABOVE = {
    "\u0300": "grave",
    "\u0301": "acute",
    "\u0302": "circumflex",
    "\u0303": "tilde",
    "\u0304": "macron",
    "\u0306": "breve",
    "\u0307": "dot above",
    "\u0308": "dieresis",
    "\u030a": "ring",
    "\u030b": "double acute",
    "\u030c": "caron",
}
# Accents beside the letter, not above it: the caron of ď ľ ť Ľ is an
# apostrophe, and the tonos of the Greek capitals stands at their upper left
# (the letter moves right to make room for it).
ACCENTS_BESIDE = set("ďľťĽΆΈΉΊΌΎΏ")
# the spacing form of each accent (the combining ones have no outline)
SPACING = dict(zip(ACCENTS_ABOVE, "`´ˆ˜¯˘˙¨˚˝ˇ", strict=True))


def accented_letters(font):
    """{letter with one accent over it: (base letter, accent)}"""
    accented = {}
    for cp in sorted(font.getBestCmap()):
        parts = unicodedata.normalize("NFD", chr(cp))
        if (
            len(parts) == 2
            and parts[1] in ACCENTS_ABOVE
            and parts[0].isalpha()
            and chr(cp) not in ACCENTS_BESIDE
        ):
            accented[chr(cp)] = (parts[0], parts[1])
    return accented


def _accent_bottom(font, ch):
    """Bottom of the accent of ch: the contours above its base letter."""
    base = unicodedata.normalize("NFD", ch)[0]
    base_top = top(font, DOTLESS.get(base, base))
    return min(b[1] for b in map(bbox, ([c] for c in outline(font, ch))) if b[1] >= base_top - 1)


@pytest.mark.parametrize("name", TTF_NAMES)
def test_each_accent_has_one_height(fonts, name):
    """An accent sits at the same height on every letter (Latin, Greek,
    Cyrillic) of the same case: the height it has on the first of a o e u
    (A O E U for capitals) that carries it. Letters with an ascender are not
    compared."""
    font = fonts[name]
    accented = {
        ch: parts for ch, parts in accented_letters(font).items() if parts[0] not in ASCENDERS
    }
    off = []
    for ch, (base, mark) in accented.items():
        refs = "AOEU" if base.isupper() else "aoeu"
        ref = next(
            r for r in (unicodedata.normalize("NFC", b + mark) for b in refs) if r in accented
        )
        bottom, want = _accent_bottom(font, ch), _accent_bottom(font, ref)
        if abs(bottom - want) > 2:
            off.append(f"{ch} {ACCENTS_ABOVE[mark]} at {bottom}, not {want} as on {ref}")
    check(off, name)


@pytest.mark.parametrize("name", TTF_NAMES)
def test_accents_never_touch_the_letter(fonts, name):
    """An accent is its own outline: it never runs into the letter (ĥ once
    had its circumflex fused with the stem of h)."""
    font = fonts[name]
    off = []
    for ch, (base, mark) in accented_letters(font).items():
        base = DOTLESS.get(base, base)
        expected = len(outline(font, base)) + len(outline(font, SPACING[mark]))
        if len(outline(font, ch)) < expected:
            off.append(f"{ch} has {len(outline(font, ch))} outlines, not {expected}")
    check(off, name)


@pytest.mark.parametrize("name", PROPORTIONAL)
def test_accented_letters_stand_where_their_letter_stands(fonts, name):
    """Every outline of the plain letter is in the accented one, in the same
    place: the accent is the only difference (an accent wider than the letter
    overhangs instead of pushing it aside). i and j are compared with their
    dotless forms' stems drawn as in i and j. (The Mono narrows some letters
    with wide accents on purpose, so only the proportional fonts.)"""
    font = fonts[name]
    off = []
    for ch, (base, _) in accented_letters(font).items():
        if base in "iіj":
            plain = [c for c in outline(font, base) if bbox([c])[1] < font["OS/2"].sxHeight]
        else:
            plain = outline(font, base)
        have = [bbox([c]) for c in outline(font, ch)]
        missing = [
            b
            for b in map(bbox, ([c] for c in plain))
            if not any(max(abs(p - q) for p, q in zip(b, h, strict=True)) <= 1 for h in have)
        ]
        if missing:
            off.append(f"{ch} does not contain {base} as it is drawn ({missing[0]})")
    check(off, name)


@pytest.mark.parametrize("name", PROPORTIONAL)
def test_spacing_accents_stay_in_their_advance(fonts, name):
    """´ ` ^ ¸ … stand alone: their ink stays inside their advance, centred."""
    font = fonts[name]
    off = []
    for ch in "´`ˆˇ˜~^¨˙˚˘¯˝¸˛":
        advance, _, contours = glyph_outline(font, font.getBestCmap()[ord(ch)])
        b = bbox(contours)
        left, right = b[0], advance - b[2]
        if left < 0 or right < 0 or abs(left - right) > 2:
            off.append(f"{ch} side bearings {left} and {right}")
    check(off, name)


@pytest.mark.parametrize("name", PROPORTIONAL)
def test_apostrophe_carons_stay_in_their_advance(fonts, name):
    """ď ľ ť Ľ: the apostrophe never runs into the next letter."""
    font = fonts[name]
    off = []
    for ch in "ďľťĽ":
        advance, _, contours = glyph_outline(font, font.getBestCmap()[ord(ch)])
        if bbox(contours)[2] > advance:
            off.append(f"{ch} ink ends at {bbox(contours)[2]}, past its advance {advance}")
    check(off, name)


# ---------- Cyrillic ----------


def cyrillic_capitals():
    """Capitals drawn by a builder (not accented ones)."""
    for section in ("capitals", "extended", "supplement"):
        for key, spec in LETTERS[section].items():
            if "build" in spec and "accent" not in spec:
                yield key


def cyrillic_small_capitals():
    """Lowercase letters drawn as small capitals (not accented ones)."""
    for key, spec in LETTERS["lowercase"].items():
        if "small_cap" in spec or "small_cap_latin" in spec:
            yield key
    for section, own in (
        ("extended", "extended_lowercase"),
        ("supplement", "supplement_lowercase"),
    ):
        for key, spec in LETTERS[section].items():
            lowercase = chr(codepoint(key) + 1)
            if (
                "accent" in spec
                or lowercase in LETTERS[own]
                or lowercase in LETTERS["same_as_latin"]
            ):
                continue
            yield lowercase


@pytest.mark.parametrize("name", TTF_NAMES)
def test_cyrillic_capitals_reach_the_cap_height(fonts, name):
    font = fonts[name]
    cap = font["OS/2"].sCapHeight
    off = [
        f"{ch} top {top(font, ch)}, not {cap}"
        for ch in cyrillic_capitals()
        if ch not in TALLER_BY_DESIGN and abs(top(font, ch) - cap) > 2
    ]
    check(off, name)


@pytest.mark.parametrize("name", TTF_NAMES)
def test_cyrillic_small_capitals_reach_the_x_height(fonts, name):
    font = fonts[name]
    xh = font["OS/2"].sxHeight
    off = [
        f"{ch} top {top(font, ch)}, not {xh}"
        for ch in cyrillic_small_capitals()
        if ch not in TALLER_BY_DESIGN and abs(top(font, ch) - xh) > 2
    ]
    check(off, name)


@pytest.mark.parametrize("name", PROPORTIONAL)
def test_small_capitals_keep_the_stem_weight(fonts, name):
    """Scaled down to the x-height, a small capital is thickened back, so its
    first stem is as wide as the stem of n. (The Mono narrows very wide
    letters on purpose, so only the proportional fonts are checked.)"""
    font = fonts[name]
    xh = font["OS/2"].sxHeight

    def first_stem(ch):
        xs = crossings_h(outline(font, ch), xh * 0.25)
        return xs[1] - xs[0]

    stem = first_stem("n")
    off = [
        f"{ch} stem {first_stem(ch)}, not {stem}"
        for ch in "нпцшщџыьъюњ"
        if abs(first_stem(ch) - stem) > 4
    ]
    check(off, name)


# ---------- the Mono ----------


@pytest.mark.parametrize("name", MONO)
def test_mono_ink_stays_in_the_cell(fonts, name):
    font = fonts[name]
    out = []
    for cp, glyph_name in sorted(font.getBestCmap().items()):
        advance, _, contours = glyph_outline(font, glyph_name)
        if advance and contours:
            b = bbox(contours)
            if b[0] < 0 or b[2] > advance:
                out.append(f"{describe(cp)} ink {b[0]}…{b[2]} outside 0…{advance}")
    check(out, name)


@pytest.mark.parametrize("name", MONO)
def test_mono_keeps_the_heights(fonts, name):
    """The Mono only narrows letters: each one keeps the top and the bottom it
    has in the proportional font of the same weight."""
    font, proportional = fonts[name], fonts[proportional_of(name)]
    moved = []
    for cp, glyph_name in sorted(font.getBestCmap().items()):
        if cp not in proportional.getBestCmap():
            continue  # box drawing and blocks: only in the Mono
        mono = glyph_outline(font, glyph_name)[2]
        prop = glyph_outline(proportional, proportional.getBestCmap()[cp])[2]
        if not mono or not prop:
            continue
        (_, mb, _, mt), (_, pb, _, pt) = bbox(mono), bbox(prop)
        if abs(mb - pb) > 2 or abs(mt - pt) > 2:
            moved.append(f"{describe(cp)} spans {mb}…{mt}, not {pb}…{pt}")
    check(moved, name)


@pytest.mark.parametrize("name", MONO)
def test_mono_tells_similar_letters_apart(fonts, name):
    """1 l I i and 0 O never share an outline."""
    font = fonts[name]
    for group in ("1lIi", "0O"):
        shapes = {ch: tuple(map(tuple, outline(font, ch))) for ch in group}
        assert len(set(shapes.values())) == len(group), f"{name}: some of {group} are the same"


# ---------- the known problems are still real ----------


@pytest.mark.parametrize(("name", "letter"), list(KNOWN_PROBLEMS))
def test_known_problem_is_still_there(fonts, name, letter):
    """When a known problem is fixed, remove it from KNOWN_PROBLEMS."""
    problem, still_there = KNOWN_PROBLEMS[(name, letter)]
    assert still_there(fonts, name, letter), (
        f"{name}: {letter} looks fixed ({problem}): remove it from KNOWN_PROBLEMS"
    )
