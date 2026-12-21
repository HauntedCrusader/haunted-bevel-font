"""letters.toml is consistent with the builders (no build needed)."""

import pytest

from haunted_bevel.cyrillic.alphabet import SIDEBEARINGS, Letters, codepoint, load_letters
from haunted_bevel.cyrillic.parts import LATIN_ACCENTS

LETTERS = load_letters()
SECTIONS = [
    "capitals",
    "lowercase",
    "extended",
    "extended_lowercase",
    "signs",
    "marks",
    "supplement",
    "supplement_lowercase",
]
LINES = [(section, key, spec) for section in SECTIONS for key, spec in LETTERS[section].items()]
ACCENTS = {*LATIN_ACCENTS, "dgrave", "dgrave_l", "titlo", "titlo_l"}


def test_every_section_is_there():
    assert set(LETTERS) == {*SECTIONS, "same_as_latin"}


@pytest.mark.parametrize(("section", "letter", "spec"), LINES, ids=[f"{k}" for _, k, _ in LINES])
def test_every_builder_exists(section, letter, spec):
    for field in ("build", "small_cap"):
        if field in spec:
            assert callable(getattr(Letters, spec[field], None)), (
                f"[{section}] {letter}: no builder {spec[field]!r}"
            )


@pytest.mark.parametrize(("section", "letter", "spec"), LINES, ids=[f"{k}" for _, k, _ in LINES])
def test_every_sidebearing_and_accent_is_known(section, letter, spec):
    for side in ("left", "right"):
        if side in spec:
            name, *factors = spec[side].split("*")
            assert name.startswith(("lsb:", "rsb:")) or name in SIDEBEARINGS, (
                f"[{section}] {letter}: unknown sidebearing {name!r}"
            )
            for factor in factors:
                assert factor == "lower" or float(factor) > 0
    if "accent" in spec:
        assert spec["accent"] in ACCENTS, f"[{section}] {letter}: unknown accent"
    if "base" in spec:
        assert "left" not in spec, f"[{section}] {letter}: takes the base letter's sidebearings"


def test_no_letter_twice():
    keys = [key for _, key, _ in LINES] + list(LETTERS["same_as_latin"])
    seen = set()
    twice = [k for k in keys if k in seen or seen.add(k)]
    assert not twice


def test_letters_are_in_their_blocks():
    blocks = {
        "capitals": range(0x400, 0x4A0),
        "lowercase": range(0x400, 0x4A0),
        "extended": range(0x460, 0x500),
        "extended_lowercase": range(0x460, 0x500),
        "signs": range(0x482, 0x483),
        "marks": range(0x483, 0x48A),
        "supplement": range(0x500, 0x530),
        "supplement_lowercase": range(0x500, 0x530),
    }
    for section, key, _ in LINES:
        assert codepoint(key) in blocks[section], f"[{section}] {key}"


@pytest.mark.parametrize("section", ["extended", "supplement"])
def test_capitals_with_a_lowercase_partner(section):
    """These sections draw each capital's lowercase at the next code point."""
    for key in LETTERS[section]:
        lowercase = chr(codepoint(key) + 1)
        assert key.lower() == lowercase, f"[{section}] {key}: its lowercase is not {lowercase}"


def test_whole_cyrillic_block_is_covered():
    covered = {codepoint(k) for _, k, _ in LINES} | {ord(k) for k in LETTERS["same_as_latin"]}
    covered |= {codepoint(k) + 1 for s in ("extended", "supplement") for k in LETTERS[s]}
    assert set(range(0x400, 0x530)) - covered == set()
