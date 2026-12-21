"""The build is reproducible: building again gives the committed fonts.

When it does not, the test says which letters changed and how (advance,
contours, points, ink box), so a change to the drawing shows up as a list
of letters, not as "the file differs". If the change is intended, rebuild
(`python scripts/build.py`) and commit the fonts with it.
"""

import pytest
from conftest import ALL_NAMES

from haunted_bevel.boxdrawing import RANGES
from haunted_bevel.compare import compare_fonts
from haunted_bevel.config import FONTS, VERSION
from haunted_bevel.pipeline import CSS_FILE

REBUILD = "rebuild with `python scripts/build.py` and commit the fonts with the change"
WEBFONTS = [n.replace(".ttf", ".woff2") for n in ALL_NAMES] + [CSS_FILE]


@pytest.mark.parametrize("name", ALL_NAMES)
def test_every_letter_is_as_committed(built, name):
    report = compare_fonts(FONTS / "ttf" / name, built / "ttf" / name)
    shown = "\n  ".join(report[:40]) + ("\n  …" if len(report) > 40 else "")
    assert not report, f"{name}: {len(report)} differences; {REBUILD}:\n  {shown}"


@pytest.mark.parametrize("name", ALL_NAMES)
def test_ttf_is_byte_for_byte_as_committed(built, name):
    assert (built / "ttf" / name).read_bytes() == (FONTS / "ttf" / name).read_bytes(), (
        f"{name} differs from the committed file; {REBUILD}"
    )


@pytest.mark.parametrize("name", WEBFONTS)
def test_webfonts_are_as_committed(built, name):
    new, old = built / "webfonts" / name, FONTS / "webfonts" / name
    assert new.read_bytes() == old.read_bytes(), f"webfonts/{name} differs; {REBUILD}"


@pytest.mark.parametrize("name", ALL_NAMES)
def test_version_and_monospace_flags(fonts, name):
    font = fonts[name]
    assert font["name"].getDebugName(5) == f"Version {VERSION}"
    mono = "Mono" in name
    assert font["post"].isFixedPitch == (1 if mono else 0)
    if mono:
        widths = {advance for advance, _ in font["hmtx"].metrics.values()}
        assert widths <= {0, max(widths)}  # one width (and zero for combining marks)


def test_same_characters_in_every_font(fonts):
    """Every font has the same characters, except the box-drawing and block
    characters, which only the Mono has (all of them)."""
    box = {u for block in RANGES for u in block}
    cmaps = {name: set(font.getBestCmap()) for name, font in fonts.items()}
    first = next(iter(cmaps.values())) - box
    for name, cmap in cmaps.items():
        assert cmap - box == first, f"{name}: {sorted((cmap - box) ^ first)[:20]}"
        expected = box if "Mono" in name else set()
        assert cmap & box == expected, f"{name}: box drawing {sorted(expected ^ (cmap & box))[:10]}"
