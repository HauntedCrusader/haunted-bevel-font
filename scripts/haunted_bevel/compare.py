"""What changed between two builds of a font, letter by letter.

Glyphs are matched by the character they show (not by glyph name or
order), so the report reads "Ж (U+0416): advance 612 → 618" rather than
"glyph 803 differs".
"""

import unicodedata
from pathlib import Path

from fontTools.ttLib import TTFont

# tables compared glyph by glyph; any other table is compared whole
GLYPH_TABLES = {"glyf", "loca", "hmtx", "cmap", "post", "GlyphOrder"}
# tables that change whenever the outlines change (hinting, sizes, checksums)
FOLLOWING_TABLES = {"head", "hhea", "maxp", "fpgm", "prep", "cvt ", "gasp", "OS/2"}


def describe(codepoint: int) -> str:
    """ "Ж (U+0416)", or the Unicode name for invisible characters."""
    ch = chr(codepoint)
    shown = ch if unicodedata.category(ch)[0] not in "CMZ" else unicodedata.name(ch, "?").lower()
    return f"{shown} (U+{codepoint:04X})"


def glyph_outline(font: TTFont, name: str):
    """(advance, lsb, contours as lists of points) of a glyph."""
    glyf = font["glyf"]
    glyph = glyf[name]
    advance, lsb = font["hmtx"][name]
    if glyph.numberOfContours <= 0 and not glyph.isComposite():
        return advance, lsb, []
    coords, ends, _ = glyph.getCoordinates(glyf)
    contours, start = [], 0
    for end in ends:
        contours.append([tuple(p) for p in coords[start : end + 1]])
        start = end + 1
    return advance, lsb, contours


def _box(contours):
    xs = [x for c in contours for x, _ in c]
    ys = [y for c in contours for _, y in c]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def _outline_changes(old, new) -> list[str]:
    (adv0, lsb0, c0), (adv1, lsb1, c1) = old, new
    changes = []
    if adv0 != adv1:
        changes.append(f"advance {adv0} → {adv1}")
    if lsb0 != lsb1:
        changes.append(f"left sidebearing {lsb0} → {lsb1}")
    if len(c0) != len(c1):
        changes.append(f"{len(c0)} → {len(c1)} contours")
    elif c0 != c1:
        points = [(len(a), len(b)) for a, b in zip(c0, c1, strict=True)]
        moved = [i for i, (a, b) in enumerate(zip(c0, c1, strict=True)) if a != b]
        detail = []
        for i in moved[:3]:
            a, b = points[i]
            if a != b:
                detail.append(f"contour {i + 1}: {a} → {b} points")
            else:
                shift = max(
                    max(abs(p[0] - q[0]), abs(p[1] - q[1]))
                    for p, q in zip(c0[i], c1[i], strict=True)
                )
                detail.append(f"contour {i + 1}: points moved up to {shift} units")
        changes.append("; ".join(detail) + ("…" if len(moved) > 3 else ""))
    if c0 != c1 and _box(c0) != _box(c1):
        changes.append(f"ink box {_box(c0)} → {_box(c1)}")
    return changes


def compare_fonts(reference: Path, built: Path) -> list[str]:
    """One line per difference: changed letters first, then other tables."""
    old, new = TTFont(reference), TTFont(built)
    old_cmap, new_cmap = old.getBestCmap(), new.getBestCmap()
    report = []
    for codepoint in sorted(set(old_cmap) | set(new_cmap)):
        label = describe(codepoint)
        if codepoint not in new_cmap:
            report.append(f"{label}: missing from the new build")
            continue
        if codepoint not in old_cmap:
            report.append(f"{label}: new in this build")
            continue
        changes = _outline_changes(
            glyph_outline(old, old_cmap[codepoint]), glyph_outline(new, new_cmap[codepoint])
        )
        if changes:
            report.append(f"{label}: {', '.join(changes)}")
    letters_changed = bool(report)
    for tag in sorted(set(old.keys()) | set(new.keys())):
        if tag in GLYPH_TABLES or (letters_changed and tag in FOLLOWING_TABLES):
            continue
        if tag not in old or tag not in new:
            report.append(f"table {tag!r}: {'added' if tag in new else 'removed'}")
        elif old.getTableData(tag) != new.getTableData(tag):
            report.append(f"table {tag!r}: changed")
    return report
