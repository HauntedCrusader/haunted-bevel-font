"""The build of Haunted Bevel and Haunted Bevel Mono from Rajdhani.

pipeline.py runs these steps for each weight, in this order:

1. finishing.strip_hinting: Rajdhani's hinting goes (the outlines change).
2. chamfer.chamfer_outlines: every rounded corner becomes a straight cut.
3. marks.redraw_marks: accents and punctuation redrawn at 45°.
4. latin.add_latin, greek.add_greek, cyrillic.add_cyrillic: the new
   characters, built from the font's own parts.
5. finishing.drop_devanagari.
6. monospace.make_monospace (Mono only): one width for every glyph.
7. finishing.finish: clean-up, and every cut made exactly 45°
   (chamfer.square_chamfers).
8. naming: names and metadata; then ttfautohint.

geometry.py and glyphs.py are the shared tools (polygons; reading and
writing glyphs). config.py has the version, the families and the paths.
"""
