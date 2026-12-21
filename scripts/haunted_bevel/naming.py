"""Names and metadata: the `name` table and the OS/2 fields that describe the font."""

from fontTools.otlLib.builder import buildStatTable
from fontTools.ttLib import TTFont

from .config import LICENSE_URL, REPO, VERSION, WEIGHTS, YEAR, style_name

COPYRIGHT = (
    "Copyright 2014 Indian Type Foundry (Rajdhani, the original design). "
    f"Copyright {YEAR} Haunted Forge (Haunted Bevel)."
)
LICENSE = (
    "This Font Software is licensed under the SIL Open Font License, Version 1.1. "
    f"This license is available with a FAQ at: {LICENSE_URL}"
)
DESCRIPTION = "A sci-fi typeface with chamfered corners, derived from Rajdhani."
DESIGNERS = "Satya Rajpurohit, Jyotish Sonowal (Rajdhani); Haunted Forge (Haunted Bevel)"
MANUFACTURER = "Haunted Forge"

# Regular, Italic, Bold and Bold Italic form the basic style-linked family
# ("RIBBI"); the other weights are families of their own in name ID 1 (with
# their own upright and italic), linked by IDs 16/17.
LINKED_WEIGHTS = ("Regular", "Bold")


def _setter(font: TTFont):
    name = font["name"]

    def put(name_id: int, text: str):
        name.setName(text, name_id, 3, 1, 0x409)  # Windows/Unicode, English (no Mac records)

    return put


def postscript_name(family: str, style: str) -> str:
    return f"{family.replace(' ', '')}-{style.replace(' ', '')}"


def set_style_names(font: TTFont, family: str, weight: str, italic: bool = False):
    """Family and style names (IDs 1, 2, 4, 6, 16, 17)."""
    style = style_name(weight, italic)
    name = font["name"]
    for name_id in (1, 2, 4, 6, 16, 17):
        name.removeNames(nameID=name_id)
    put = _setter(font)
    if weight in LINKED_WEIGHTS:
        put(1, family)
        put(2, style)
    else:
        put(1, f"{family} {weight}")
        put(2, "Italic" if italic else "Regular")
        put(16, family)
        put(17, style)
    put(4, f"{family} {style}")
    put(6, postscript_name(family, style))


def set_metadata(font: TTFont, family: str, style: str):
    """Copyright, version, credits and license (the rest of the name table),
    and the matching head and OS/2 fields."""
    name = font["name"]
    # 7 = trademark: Rajdhani's ("Rajdhani is a trademark of Indian Type
    # Foundry") does not apply to Haunted Bevel, and there is no new one.
    for name_id in (0, 3, 5, 7, 8, 9, 10, 11, 12, 13, 14):
        name.removeNames(nameID=name_id)
    name.removeNames(platformID=1)  # old Mac name records

    put = _setter(font)
    put(0, COPYRIGHT)
    put(3, f"{VERSION};NONE;{postscript_name(family, style)}")
    put(5, f"Version {VERSION}")
    put(8, MANUFACTURER)
    put(9, DESIGNERS)
    put(10, DESCRIPTION)
    put(11, REPO)
    put(12, REPO)
    put(13, LICENSE)
    put(14, LICENSE_URL)

    font["head"].fontRevision = float(VERSION)
    os2 = font["OS/2"]
    os2.achVendID = "NONE"
    os2.fsType = 0  # installable: the OFL allows embedding without restrictions
    os2.recalcUnicodeRanges(font)
    os2.recalcCodePageRanges(font)

    # Clipping metrics have to cover every glyph (the new ones included).
    glyf = font["glyf"]
    y_max = max(getattr(glyf[g], "yMax", 0) for g in font.getGlyphOrder())
    y_min = min(getattr(glyf[g], "yMin", 0) for g in font.getGlyphOrder())
    os2.usWinAscent = max(os2.usWinAscent, y_max)
    os2.usWinDescent = max(os2.usWinDescent, -y_min)


def add_stat(font: TTFont, weight: str, italic: bool = False):
    """The STAT table: where this font sits on the weight axis and the italic
    axis (only its own place: a static font names no other style). Programs
    use it to name and group the styles; fontbakery requires it once a
    family has italics."""
    own_weight = {"value": WEIGHTS[weight], "name": weight}
    if weight == "Regular":  # elided from names ("Italic", not "Regular Italic")
        own_weight.update(flags=0x2, linkedValue=WEIGHTS["Bold"])
    if italic:
        own_slant = {"value": 1, "name": "Italic"}
    else:
        own_slant = {"value": 0, "name": "Roman", "flags": 0x2, "linkedValue": 1}
    axes = [
        {"tag": "wght", "name": "Weight", "values": [own_weight]},
        {"tag": "ital", "name": "Italic", "values": [own_slant]},
    ]
    buildStatTable(font, axes, elidedFallbackName=2, windowsNames=True, macNames=False)
