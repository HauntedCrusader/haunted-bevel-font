"""Cyrillic for Haunted Bevel: the Cyrillic block (U+0400–04FF) and the
Cyrillic Supplement (U+0500–052F).

Built from the font's own parts after chamfering and after the accents are
redrawn, so every outline is straight lines and the cuts follow the same
rules:

- letters that Cyrillic shares with Latin (А В Е К М Н О Р С Т Х Ѕ І Ј,
  а е о р с у х ѕ і ј, Ѐ Ё Ї ѐ ё ї ћ…) point to the Latin glyphs;
- the other capitals are drawn with the measurements of H, E, O, N, K and P
  (stem, bar, corner cuts, crossbar height, diagonal thickness): metrics.py;
- most lowercase letters are small capitals: the capital is scaled to the
  x-height and then thickened back, so stems and bars keep their weight
  (parts.py, Parts.small_cap);
- б, ф, ђ and some extended letters have lowercase forms of their own.

Sidebearings come from Latin letters with the same kind of side (stem,
round, bowl, diagonal…), so Cyrillic and Latin space alike.

What each letter is made of is data: letters.toml has one line per letter
(its builder, sidebearings and accent). The code:

- metrics.py: the measurements;
- parts.py: tails, hooks, shoulders, accents, small capitals;
- capitals.py, extended.py, supplement.py, lowercase.py: one builder per
  letter, named after its Unicode name;
- alphabet.py: reads letters.toml and adds the glyphs.
"""

from .alphabet import add_cyrillic

__all__ = ["add_cyrillic"]
