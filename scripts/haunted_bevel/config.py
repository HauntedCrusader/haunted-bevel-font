"""Everything about the release that is not drawing: version, names, paths."""

from dataclasses import dataclass
from pathlib import Path

# The font says "Version 1.000"; on GitHub this is the release v1.0.0.
VERSION = "1.000"
# head.created / head.modified. A fixed date keeps the build reproducible:
# the same sources always give the same bytes. Set it to the release day.
RELEASED = "Mon Dec 21 00:00:00 2026"
YEAR = "2026"
REPO = "https://github.com/HauntedCrusader/haunted-bevel-font"
LICENSE_URL = "https://openfontlicense.org"

CHAMFER = 0.5  # half of every rounded corner becomes the 45° cut
MONO_WIDTH = 540  # advance width of every glyph in the Mono (units per em: 1000)


@dataclass(frozen=True)
class Family:
    name: str  # "Haunted Bevel"
    file_prefix: str  # "HauntedBevel" → HauntedBevel-Regular.ttf
    monospaced: bool


FAMILIES = (
    Family("Haunted Bevel", "HauntedBevel", monospaced=False),
    Family("Haunted Bevel Mono", "HauntedBevelMono", monospaced=True),
)
WEIGHTS = {"Regular": 400, "Medium": 500, "SemiBold": 600, "Bold": 700}
ITALIC_ANGLE = 10  # degrees: the italics are the upright letters slanted


def style_name(weight: str, italic: bool) -> str:
    """ "Bold", "Bold Italic"; the Regular's italic is just "Italic"."""
    if not italic:
        return weight
    return "Italic" if weight == "Regular" else f"{weight} Italic"


def file_name(family: Family, weight: str, italic: bool, suffix: str) -> str:
    """HauntedBevel-Bold.ttf, HauntedBevel-BoldItalic.woff2…"""
    return f"{family.file_prefix}-{style_name(weight, italic).replace(' ', '')}{suffix}"


# every style of a family: each weight upright, then its italic
STYLES = [(weight, italic) for weight in WEIGHTS for italic in (False, True)]

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "sources" / "Rajdhani"  # Rajdhani-<Style>.woff2
FONTS = ROOT / "fonts"  # fonts/ttf/ and fonts/webfonts/
