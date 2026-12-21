<p align="center">
  <img src="documentation/haunted-bevel.png" alt="Haunted Bevel — a sci-fi typeface with chamfered corners. Four weights with italics, a Mono, Latin, Greek and Cyrillic." width="100%">
</p>

# Haunted Bevel

[![Check](https://github.com/HauntedCrusader/haunted-bevel-font/actions/workflows/check.yml/badge.svg)](https://github.com/HauntedCrusader/haunted-bevel-font/actions/workflows/check.yml)

A sci-fi typeface with chamfered corners for Latin, Greek and Cyrillic,
derived from [Rajdhani](https://fonts.google.com/specimen/Rajdhani). It is
the typeface of [Haunted Forge](https://hauntedforge.com) and its design
system, and it is free for anyone to use under the
[SIL Open Font License 1.1](OFL.txt).

- **3 scripts, more than 400 languages:** Latin, Greek and Cyrillic cover
  316 languages written in Latin, more than 80 written in Cyrillic, and
  Greek (counted with [Hyperglot](https://hyperglot.rosettatype.com)).
- **Two families:** Haunted Bevel (proportional) and Haunted Bevel Mono
  (every glyph the same width).
- **Four weights each:** Regular 400, Medium 500, SemiBold 600, Bold 700,
  each upright and italic (the letters slanted 10°).
- **855 characters:** full Latin for the languages of Western and Central
  Europe, the complete modern Greek alphabet, all of Cyrillic and the
  Cyrillic Supplement (U+0400–052F), superiors, fractions, arrows, math,
  logic and set symbols, and currency signs. The Mono adds the 160
  box-drawing and block characters (1,015 in all). Plus the combining
  accents (U+0300–030C, U+0326–0328), which sit on any letter: text that
  writes ά as α followed by U+0301 shows it just like ά.
- **Cyrillic:** Russian, Ukrainian,
  Belarusian, Bulgarian, Serbian, Macedonian, Kazakh, Kyrgyz, Tatar, Bashkir,
  Chuvash, Mongolian, Tajik, Uzbek, Abkhaz, Chukchi, Komi (Molodtsov), Kurdish
  Cyrillic and more, plus the historic letters and signs of Church Slavonic
  that are in the Cyrillic block.
- **TTF** for your computer, **WOFF2** for the web, hinted for small sizes.

<p align="center">
  <img src="documentation/weights.png" alt="The four weights of Haunted Bevel and Haunted Bevel Mono, upright and italic." width="100%">
</p>

## Download

Download the ZIP of the [latest release](https://github.com/HauntedCrusader/haunted-bevel-font/releases/latest),
or take the files straight from this repository:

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
em { font-style: italic; }
```

Each file (one weight, upright or italic) is about 47 KB; the Mono, with its
box-drawing characters, about 53 KB.

## Characters

Every character, in six of the styles. Click a style to open it.

<details open>
<summary><b>Haunted Bevel Regular</b></summary>
<p align="center">
  <img src="documentation/characters-regular.png" alt="All 855 characters of Haunted Bevel Regular." width="100%">
</p>
</details>

<details>
<summary><b>Haunted Bevel Bold</b></summary>
<p align="center">
  <img src="documentation/characters-bold.png" alt="All 855 characters of Haunted Bevel Bold." width="100%">
</p>
</details>

<details>
<summary><b>Haunted Bevel Italic</b></summary>
<p align="center">
  <img src="documentation/characters-italic.png" alt="All 855 characters of Haunted Bevel Italic." width="100%">
</p>
</details>

<details>
<summary><b>Haunted Bevel Mono Regular</b></summary>
<p align="center">
  <img src="documentation/characters-mono-regular.png" alt="All 1,015 characters of Haunted Bevel Mono Regular, box drawing included." width="100%">
</p>
</details>

<details>
<summary><b>Haunted Bevel Mono Bold</b></summary>
<p align="center">
  <img src="documentation/characters-mono-bold.png" alt="All 1,015 characters of Haunted Bevel Mono Bold, box drawing included." width="100%">
</p>
</details>

<details>
<summary><b>Haunted Bevel Mono Italic</b></summary>
<p align="center">
  <img src="documentation/characters-mono-italic.png" alt="All 1,015 characters of Haunted Bevel Mono Italic, box drawing included." width="100%">
</p>
</details>

## Haunted Bevel Mono

The same design with every glyph the same width, for code, terminals and
tables. Zero has a bar; `1`, `l` and `I` have serifs so they never look alike.
It also has every box-drawing and block character (─ │ ┌ ╔ ╭ █ ░…), drawn to
fill the whole cell, so frames, tables and progress bars in a terminal join
up from one character to the next and from one line to the next (their
corners are cut at 45° too). In the italics they stay upright.

<p align="center">
  <img src="documentation/mono.png" alt="A JavaScript sample and a terminal panel set in Haunted Bevel Mono." width="100%">
</p>

## Build from source

The fonts are generated from the Rajdhani files in
[`sources/Rajdhani/`](sources/Rajdhani); nothing is edited by hand, and the
build is reproducible: the same sources always give the same bytes.
Python 3.11 or newer:

```sh
pip install -r requirements.txt
python scripts/build.py          # writes fonts/ttf/ and fonts/webfonts/
python scripts/specimens.py      # optional: the pictures in documentation/,
                                 # social-preview.png included
                                 # (needs: playwright install chromium)
```

The build lives in [`scripts/haunted_bevel/`](scripts/haunted_bevel); each
weight goes through these steps, in this order
([`pipeline.py`](scripts/haunted_bevel/pipeline.py)):

| Module | What it does |
| --- | --- |
| [`chamfer.py`](scripts/haunted_bevel/chamfer.py) | Turns every rounded corner into a straight cut; at the end, makes every cut exactly 45° |
| [`marks.py`](scripts/haunted_bevel/marks.py) | Redraws accents and punctuation with straight lines and 45° |
| [`latin.py`](scripts/haunted_bevel/latin.py) | Adds the missing Latin characters, superiors, fractions, arrows, math and currency signs |
| [`greek.py`](scripts/haunted_bevel/greek.py) | Adds the Greek alphabet |
| [`cyrillic/`](scripts/haunted_bevel/cyrillic) | Adds Cyrillic and the Cyrillic Supplement, drawn with the measurements of H, E, O, N, K and P; what each letter is made of (builder, sidebearings, accent) is in [`letters.toml`](scripts/haunted_bevel/cyrillic/letters.toml) |
| [`monospace.py`](scripts/haunted_bevel/monospace.py) | Makes the Mono family |
| [`boxdrawing.py`](scripts/haunted_bevel/boxdrawing.py) | The Mono's box-drawing characters and block elements |
| [`finishing.py`](scripts/haunted_bevel/finishing.py) | Removes Rajdhani's hinting and Devanagari; the clean-up before hinting |
| [`naming.py`](scripts/haunted_bevel/naming.py) | Names, version and metadata |
| [`italic.py`](scripts/haunted_bevel/italic.py) | Makes each italic: the finished upright font, slanted 10° |

[`geometry.py`](scripts/haunted_bevel/geometry.py) and
[`glyphs.py`](scripts/haunted_bevel/glyphs.py) are the shared tools, and
[`config.py`](scripts/haunted_bevel/config.py) holds the version, the
families and the paths. What changed from Rajdhani, step by step, is in
[FONTLOG.txt](FONTLOG.txt).

### Tests, code style and font checks

```sh
pip install -r requirements-dev.txt
pytest                           # a full build, compared letter by letter and byte
                                 # for byte, and the rules of the design
ruff check scripts tests         # lint
ruff format scripts tests        # format
python scripts/check_fonts.py    # fontbakery; HTML reports in fontbakery-report/
```

A change to the drawing makes the build test fail until the fonts in
`fonts/` are rebuilt and committed with it, so the fonts in the repository
always match the code. The failure lists the letters that changed and how
(advance, contours, ink box); to see the same before committing:

```sh
python scripts/build.py --out /tmp/new
python scripts/compare_fonts.py fonts/ttf /tmp/new/ttf
```

The rules of the design (dots are square, small capitals keep the stem
weight, the Mono's ink stays in its cell…) are in
[`tests/test_design.py`](tests/test_design.py), with the letters that leave a
rule on purpose and the problems known but not fixed yet; that each italic
is its upright slanted is in [`tests/test_italic.py`](tests/test_italic.py). The library versions in `requirements.txt` are exact
for the same reason: to update one, change it, rebuild and commit the fonts.

[GitHub Actions](.github/workflows/check.yml) runs all four on every push
and pull request; the fontbakery reports are attached to each run.

## Known limitations

- **No Asian scripts.** Haunted Bevel covers Latin, Greek and Cyrillic.
  Reaching the East is a dream, far off and uncertain: maybe one day,
  Chinese (Hanzi), Japanese (Kanji, Hiragana and Katakana), Devanagari
  and Bengali (Hindi, Marathi, Nepali, Bengali and other languages of South
  Asia). Who knows…
- **Static fonts only:** each weight and style is a file of its own; there
  is no variable font with every weight from 400 to 700 in one file.

## License

Haunted Bevel is licensed under the [SIL Open Font License 1.1](OFL.txt):
you can use it for free in any project, personal or commercial, and you can
modify and share it. You cannot sell the fonts by themselves, and modified
versions must stay under the same license.

Haunted Bevel is a modified version of Rajdhani by Indian Type Foundry
(Satya Rajpurohit, Jyotish Sonowal), also under the OFL. Indian Type
Foundry is credited as the author of the original design; it is not
affiliated with Haunted Bevel and does not endorse it.