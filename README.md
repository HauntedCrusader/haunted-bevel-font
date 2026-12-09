<p align="center">
  <img src="documentation/haunted-bevel.png" alt="Haunted Bevel — a sci-fi typeface with chamfered corners. Four weights, a Mono, Latin, Greek and Cyrillic." width="100%">
</p>

# Haunted Bevel

A sci-fi typeface with chamfered corners for Latin, Greek and Cyrillic,
derived from [Rajdhani](https://fonts.google.com/specimen/Rajdhani). It is
the typeface of [Haunted Forge](https://hauntedforge.com) and its design
system, and it is free for anyone to use under the
[SIL Open Font License 1.1](OFL.txt).

- **Two families:** Haunted Bevel (proportional) and Haunted Bevel Mono
  (every glyph the same width).
- **Four weights each:** Regular 400, Medium 500, SemiBold 600, Bold 700.
- **791 characters:** full Latin for the languages of Western and Central
  Europe, the complete modern Greek alphabet, all of Cyrillic and the
  Cyrillic Supplement (U+0400–052F), superiors, fractions, arrows, math and
  currency signs.
- **Cyrillic:** Russian, Ukrainian,
  Belarusian, Bulgarian, Serbian, Macedonian, Kazakh, Kyrgyz, Tatar, Bashkir,
  Chuvash, Mongolian, Tajik, Uzbek, Abkhaz, Chukchi, Komi (Molodtsov), Kurdish
  Cyrillic and more, plus the historic letters and signs of Church Slavonic
  that are in the Cyrillic block.
- **TTF** for your computer, **WOFF2** for the web, hinted for small sizes.

<p align="center">
  <img src="documentation/weights.png" alt="The four weights of Haunted Bevel and Haunted Bevel Mono." width="100%">
</p>

## Download

Take the files straight from this repository (or *Code → Download ZIP*
for everything at once):

| Folder | Use it for |
| --- | --- |
| [`fonts/ttf/`](fonts/ttf) | Installing on Windows, macOS or Linux (design tools, Office, code editors) |
| [`fonts/webfonts/`](fonts/webfonts) | Websites (`.woff2` + a ready-made CSS file) |

**Install on your computer:** open the `.ttf` files and choose *Install*
(Windows, macOS), or copy them to `~/.local/share/fonts/` (Linux).

## Use on the web

Copy the `fonts/webfonts/` folder into your site and link the CSS file:

```html
<link rel="stylesheet" href="webfonts/haunted-bevel.css">
```

```css
body { font-family: "Haunted Bevel", sans-serif; }
code, pre { font-family: "Haunted Bevel Mono", monospace; }
h1 { font-weight: 700; }
```

Each weight is about 43 KB.

## Characters

<p align="center">
  <img src="documentation/characters.png" alt="All 791 characters of Haunted Bevel." width="100%">
</p>

## Haunted Bevel Mono

The same design with every glyph the same width, for code, terminals and
tables. Zero has a bar; `1`, `l` and `I` have serifs so they never look alike.

<p align="center">
  <img src="documentation/mono.png" alt="A JavaScript sample set in Haunted Bevel Mono." width="100%">
</p>

## Build from source

The fonts are generated from the Rajdhani files in
[`sources/Rajdhani/`](sources/Rajdhani); nothing is edited by hand.
Python 3.10 or newer:

```sh
pip install -r requirements.txt
python scripts/build.py          # writes fonts/ttf/ and fonts/webfonts/
python scripts/specimens.py      # optional: the pictures in documentation/,
                                 # social-preview.png included
                                 # (needs: playwright install chromium)
```

| Script | What it does |
| --- | --- |
| [`scripts/build.py`](scripts/build.py) | Runs every step below for both families and all four weights, sets names and metadata, hints with ttfautohint |
| [`scripts/chamfer.py`](scripts/chamfer.py) | Turns every rounded corner into a chamfer |
| [`scripts/marks.py`](scripts/marks.py) | Redraws accents and punctuation with straight lines and 45° |
| [`scripts/extend.py`](scripts/extend.py) | Adds the missing Latin characters and the Greek alphabet; removes Devanagari |
| [`scripts/cyrillic.py`](scripts/cyrillic.py) | Adds Cyrillic and the Cyrillic Supplement, built from the font's own measurements |
| [`scripts/monospace.py`](scripts/monospace.py) | Makes the Mono family |

What changed from Rajdhani, step by step, is in [FONTLOG.txt](FONTLOG.txt).

## Roadmap

Planned for future versions:

- [ ] Kerning, for better spacing between pairs like AV, To and Ty
- [ ] Vietnamese
- [ ] Devanagari (Hindi), redrawn in the chamfered style
- [ ] Box-drawing and block characters in the Mono, for terminal interfaces
- [ ] More arrows, math symbols and currency signs
- [ ] Italic
- [ ] A variable font: every weight from 400 to 700 in one file

## License

Haunted Bevel is licensed under the [SIL Open Font License 1.1](OFL.txt):
you can use it for free in any project, personal or commercial, and you can
modify and share it. You cannot sell the fonts by themselves, and modified
versions must stay under the same license.

Haunted Bevel is a modified version of Rajdhani by Indian Type Foundry
(Satya Rajpurohit, Jyotish Sonowal), also under the OFL. Indian Type
Foundry is credited as the author of the original design; it is not
affiliated with Haunted Bevel and does not endorse it.