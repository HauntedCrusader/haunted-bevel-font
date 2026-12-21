"""Shared fixtures: one full build per test session, in a temporary folder."""

import pytest
from fontTools.ttLib import TTFont

from haunted_bevel.config import FAMILIES, STYLES, WEIGHTS, file_name
from haunted_bevel.pipeline import build_all

# the upright fonts (the drawing is checked on these) …
TTF_NAMES = [file_name(family, weight, False, ".ttf") for family in FAMILIES for weight in WEIGHTS]
# … their italics, and every file of the build
ITALIC_NAMES = [
    file_name(family, weight, True, ".ttf") for family in FAMILIES for weight in WEIGHTS
]
ALL_NAMES = [file_name(family, w, i, ".ttf") for family in FAMILIES for w, i in STYLES]


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """The folder of a fresh build (ttf/ and webfonts/)."""
    out = tmp_path_factory.mktemp("fonts")
    build_all(out, log=lambda *_: None)
    return out


@pytest.fixture(scope="session")
def fonts(built):
    """Every freshly built TTF (italics included), by file name."""
    return {name: TTFont(built / "ttf" / name) for name in ALL_NAMES}
