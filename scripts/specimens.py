"""Render the pictures in documentation/ from the built fonts.

    pip install -r requirements.txt && playwright install chromium
    python scripts/specimens.py

Optional: only needed to refresh the pictures in the README and the
repository's social preview. Each picture is an HTML page that loads
fonts/webfonts/ and is screenshotted with Chromium.
"""

import html
import unicodedata
from pathlib import Path

import oxipng
from fontTools.ttLib import TTFont
from playwright.sync_api import sync_playwright

from haunted_bevel.config import FAMILIES, FONTS, ROOT, STYLES, WEIGHTS, style_name

DOC = ROOT / "documentation"
WEB = FONTS / "webfonts"

INK, DIM, FAINT, BG = "#F0F3F4", "#B4BCCA", "#7E8796", "#000"
LINE = "rgba(255,255,255,.16)"
WIDTH = 1280  # every picture is 1280 CSS px wide
SOCIAL = (1280, 640)  # GitHub's social preview size

# a frame with a 45° cut on two corners, drawn as a 1 px line
CHAMFERED = (
    "polygon(var(--c) 0, 100% 0, 100% calc(100% - var(--c)),"
    " calc(100% - var(--c)) 100%, 0 100%, 0 var(--c))"
)
BASE_CSS = f"""
@import url("{(WEB / "haunted-bevel.css").as_uri()}");
* {{ box-sizing: border-box; margin: 0; }}
html, body {{ background: {BG}; color: {INK}; }}
body {{ position: relative; z-index: 0; }}
body {{ width: {WIDTH}px; padding: 56px 64px; font-family: "Haunted Bevel"; }}
.label {{ font-family: "Haunted Bevel Mono"; font-size: 14px; color: {FAINT};
          text-transform: uppercase; letter-spacing: .08em; }}
.frame {{ --c: 24px; position: relative; padding: 40px 44px; }}
.frame::before, .frame::after {{ content: ""; position: absolute; z-index: -1;
  clip-path: {CHAMFERED}; }}
.frame::before {{ inset: 0; background: rgba(255,255,255,.22); }}
.frame::after {{ inset: 1px; background: {BG}; --c: 23.6px; }}
"""


def page(body: str, css: str = "") -> str:
    """A complete HTML page with the shared styles."""
    return (
        f'<!doctype html><html><head><meta charset="utf-8"><style>{BASE_CSS}</style>'
        f"</head><body>{css}{body}</body></html>"
    )


def banner() -> str:
    """1280 × 640. The frame sits 48 px from every edge and all text 96 px
    in, clear of the crops other sites make (LinkedIn and Facebook trim about
    30 px from each side)."""
    w, h = SOCIAL
    m, c = 48.5, 24  # margin (a half pixel, so the 1 px line stays crisp) and corner cut
    points = (
        f"{m + c},{m} {w - m},{m} {w - m},{h - m - c} {w - m - c},{h - m} {m},{h - m} {m},{m + c}"
    )
    css = f"""
<style>
body {{ width: {w}px; height: {h}px; padding: 0; position: relative; overflow: hidden; }}
svg {{ position: absolute; inset: 0; }}
.top {{ position: absolute; left: 96px; top: 96px; }}
.title {{ position: absolute; left: 96px; top: 150px; }}
.name {{ font-size: 124px; font-weight: 700; line-height: .95; letter-spacing: .01em; }}
.tagline {{ font-size: 28px; font-weight: 500; color: {DIM}; margin-top: 20px; }}
.bottom {{ position: absolute; left: 96px; right: 96px; bottom: 96px;
           display: flex; justify-content: space-between; align-items: baseline; }}
.sig {{ font-family: "Haunted Bevel Mono"; font-size: 22px; color: {DIM}; }}
.sig b {{ color: {INK}; font-weight: 400; }}
.sample {{ font-family: 'Haunted Bevel Mono'; font-size: 22px; color: {FAINT}; }}
</style>"""
    body = f"""
<svg width="{w}" height="{h}"><polygon points="{points}" fill="none"
  stroke="rgba(255,255,255,.28)" stroke-width="1"/></svg>
<div class="top label">SIL Open Font License 1.1 · derived from Rajdhani</div>
<div class="title">
  <div class="name">Haunted<br>Bevel</div>
  <div class="tagline">
    A sci-fi typeface with chamfered corners. Four weights, a Mono, Latin, Greek and Cyrillic.</div>
</div>
<div class="bottom">
  <div class="sig"><b>@</b>HauntedCrusader</div>
  <div class="sample">Aa Bb 0123456789 Αα Ωω Жж Яя</div>
</div>"""
    return page(body, css)


def weights() -> str:
    """Every weight of both families, upright and italic."""
    css = f"""<style>
.row {{ display: flex; gap: 28px; align-items: baseline; border-top: 1px solid {LINE};
        padding: 12px 0; }}
.row .label {{ width: 190px; }}
.row .text {{ font-size: 38px; white-space: nowrap; }}
</style>"""
    rows = ""
    for i, family in enumerate(FAMILIES):
        top = 0 if i == 0 else 40
        rows += f'<div class="label" style="margin:{top}px 0 14px">{family.name}</div>'
        for weight, italic in STYLES:
            look = f"font-family:'{family.name}';font-weight:{WEIGHTS[weight]}"
            look += ";font-style:italic" if italic else ""
            rows += (
                f'<div class="row"><span class="label">{style_name(weight, italic)}'
                f" {WEIGHTS[weight]}</span>"
                f'<span class="text" style="{look}">'
                "The forge never stops · Σιδηρουργείο · Кузница</span></div>"
            )
    return page(rows, css)


CHARACTER_GROUPS = [
    ("Basic Latin", lambda u: u < 0x80),
    ("Latin-1 and Latin Extended", lambda u: 0x80 <= u < 0x300),
    ("Greek", lambda u: 0x370 <= u < 0x400),
    ("Cyrillic", lambda u: 0x400 <= u < 0x530),
    (
        "Punctuation, symbols, currencies",
        lambda u: (u >= 0x2000 and not 0x2500 <= u < 0x25A0) or 0x300 <= u < 0x370,
    ),
    ("Box drawing and blocks (Mono only)", lambda u: 0x2500 <= u < 0x25A0),
]

# the variations shown in the README, one picture each: file suffix, family,
# weight, italic
CHARACTER_SHEETS = [
    ("regular", "Haunted Bevel", "Regular", False),
    ("bold", "Haunted Bevel", "Bold", False),
    ("italic", "Haunted Bevel", "Regular", True),
    ("mono-regular", "Haunted Bevel Mono", "Regular", False),
    ("mono-bold", "Haunted Bevel Mono", "Bold", False),
    ("mono-italic", "Haunted Bevel Mono", "Regular", True),
]


def characters(family: str, weight: str, italic: bool) -> str:
    """Every character of one style (not controls, spaces or combining
    marks), by group, set in that style."""
    font_file = f"{family.replace(' ', '')}-{style_name(weight, italic).replace(' ', '')}.woff2"
    font = TTFont(WEB / font_file)
    chars = sorted(u for u in font.getBestCmap() if unicodedata.category(chr(u))[0] not in "CZM")
    look = f"font-family:'{family}';font-weight:{WEIGHTS[weight]}"
    look += ";font-style:italic" if italic else ""
    css = f"""<style>
.grid {{ display: grid; grid-template-columns: repeat(24, 1fr);
         border-left: 1px solid {LINE}; border-top: 1px solid {LINE}; }}
.grid > span {{ display: flex; align-items: center; justify-content: center; height: 48px;
              font-size: 28px; border-right: 1px solid {LINE}; border-bottom: 1px solid {LINE};
              {look}; }}
.title {{ font-size: 34px; {look}; }}
</style>"""
    body = f'<div class="title">{family} {style_name(weight, italic)}</div>'
    for title, in_group in CHARACTER_GROUPS:
        cells = "".join(
            f'<span title="U+{u:04X}">{html.escape(chr(u))}</span>' for u in chars if in_group(u)
        )
        if cells:
            body += (
                f'<div class="label" style="margin:28px 0 10px">{title}</div>'
                f'<div class="grid">{cells}</div>'
            )
    return page(
        body + f'<div class="label" style="margin-top:20px">{len(chars)} characters</div>', css
    )


MONO_SAMPLE = """// Haunted Bevel Mono
const tools = await fetch("/api/tools").then((r) => r.json());

for (const tool of tools.filter((t) => t.free)) {
  console.log(`${tool.name.padEnd(24)} → ${tool.url}`);
}

// 0O 1lI|  {}[]()  <= >= != ===  ½ ⅓  ∀ ∈ ⇒  α β γ  ж я ғ  € ₽ ₿"""


def terminal_sample() -> str:
    """A small terminal panel drawn with box-drawing and block characters."""
    width = 40  # inside the frame
    rows = [("build", 0.75), ("tests", 1.0), ("deploy", 0.4)]
    title = "─ forge "
    lines = ["╭" + title + "─" * (width - len(title)) + "╮"]
    for label, done in rows:
        bar = round(done * 20)
        text = f" {label:<8}{'█' * bar}{'░' * (20 - bar)} {round(done * 100):>4}% "
        lines.append("│" + text.ljust(width) + "│")
    lines.append("╰" + "─" * width + "╯")
    return "\n".join(lines)


def mono() -> str:
    """A code sample and a terminal panel in Haunted Bevel Mono."""
    css = f"""<style>
pre {{ font-family: 'Haunted Bevel Mono'; font-size: 22px; line-height: 1.6; color: {INK}; }}
pre.tui {{ line-height: normal; margin-top: 28px; color: {DIM}; }}
</style>"""
    return page(
        f'<div class="frame"><pre>{html.escape(MONO_SAMPLE)}</pre>'
        f'<pre class="tui">{html.escape(terminal_sample())}</pre></div>',
        css,
    )


def shoot(browser_page, source: str, path: Path, full_page: bool):
    """Load the HTML, wait for the fonts and save a screenshot."""
    tmp = DOC / "_specimen.html"
    tmp.write_text(source, encoding="utf-8")
    browser_page.goto(tmp.as_uri())
    browser_page.evaluate("document.fonts.ready")
    browser_page.wait_for_timeout(300)
    browser_page.screenshot(path=str(path), full_page=full_page)
    tmp.unlink()
    print(f"  {path.relative_to(ROOT)}")


def main():
    DOC.mkdir(exist_ok=True)
    pictures = {
        "haunted-bevel.png": banner(),
        "weights.png": weights(),
        "mono.png": mono(),
    } | {
        f"characters-{suffix}.png": characters(family, weight, italic)
        for suffix, family, weight, italic in CHARACTER_SHEETS
    }
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        retina = browser.new_page(viewport={"width": WIDTH, "height": 200}, device_scale_factor=2)
        for name, source in pictures.items():
            shoot(retina, source, DOC / name, full_page=True)
        # social-preview.png: the banner at exactly 1280 × 640, for GitHub
        # (Settings → Social preview)
        social = browser.new_page(
            viewport={"width": SOCIAL[0], "height": SOCIAL[1]}, device_scale_factor=1
        )
        shoot(social, banner(), DOC / "social-preview.png", full_page=False)
        browser.close()
    # lossless: the same pixels in about half the bytes
    for name in [*pictures, "social-preview.png"]:
        oxipng.optimize(DOC / name, level=4, strip=oxipng.StripChunks.safe())


if __name__ == "__main__":
    main()
