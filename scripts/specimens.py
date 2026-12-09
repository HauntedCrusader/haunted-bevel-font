"""Render the specimen images in documentation/ from the built fonts.

    pip install playwright && playwright install chromium
    python scripts/specimens.py

Optional: only needed to refresh the pictures in the README.
"""
import html
import unicodedata
from pathlib import Path

from fontTools.ttLib import TTFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "fonts" / "webfonts"
DOC = ROOT / "documentation"

INK, DIM, FAINT, BG, LINE = "#F0F3F4", "#B4BCCA", "#7E8796", "#000", "rgba(255,255,255,.16)"

BASE = f"""<!doctype html><html><head><meta charset="utf-8"><style>
@import url("{(WEB / 'haunted-bevel.css').as_uri()}");
* {{ box-sizing: border-box; margin: 0; }}
html, body {{ background: {BG}; color: {INK}; }}
body {{ position: relative; z-index: 0; }}
body {{ width: 1280px; padding: 56px 64px; font-family: "Haunted Bevel"; }}
.label {{ font-family: "Haunted Bevel Mono"; font-size: 14px; color: {FAINT};
          text-transform: uppercase; letter-spacing: .08em; }}
.frame {{ --c: 24px; position: relative; padding: 40px 44px; }}
.frame::before, .frame::after {{ content: ""; position: absolute; z-index: -1;
  clip-path: polygon(var(--c) 0, 100% 0, 100% calc(100% - var(--c)), calc(100% - var(--c)) 100%, 0 100%, 0 var(--c)); }}
.frame::before {{ inset: 0; background: rgba(255,255,255,.22); }}
.frame::after {{ inset: 1px; background: {BG}; --c: 23.6px; }}
</style></head><body>"""


def banner():
    """1280 × 640, GitHub's social preview size. The frame sits 48 px from
    every edge and all text 96 px in, clear of the crops other sites make
    (LinkedIn and Facebook trim about 30 px from each side)."""
    W, H, M, C = 1280, 640, 48.5, 24  # M: half-pixel, so the 1 px line stays crisp
    frame = (f"{M + C},{M} {W - M},{M} {W - M},{H - M - C} {W - M - C},{H - M} "
             f"{M},{H - M} {M},{M + C}")
    return BASE + f"""
<style>
body {{ width: {W}px; height: {H}px; padding: 0; position: relative; overflow: hidden; }}
svg {{ position: absolute; inset: 0; }}
.top {{ position: absolute; left: 96px; top: 96px; }}
.title {{ position: absolute; left: 96px; top: 150px; }}
.bottom {{ position: absolute; left: 96px; right: 96px; bottom: 96px;
           display: flex; justify-content: space-between; align-items: baseline; }}
.sig {{ font-family: "Haunted Bevel Mono"; font-size: 22px; color: {DIM}; }}
.sig b {{ color: {INK}; font-weight: 400; }}
</style>
<svg width="{W}" height="{H}"><polygon points="{frame}" fill="none"
  stroke="rgba(255,255,255,.28)" stroke-width="1"/></svg>
<div class="top label">SIL Open Font License 1.1 · derived from Rajdhani</div>
<div class="title">
  <div style="font-size:124px;font-weight:700;line-height:.95;letter-spacing:.01em">Haunted<br>Bevel</div>
  <div style="font-size:28px;font-weight:500;color:{DIM};margin-top:20px">
    A sci-fi typeface with chamfered corners. Four weights, a Mono, Latin, Greek and Cyrillic.</div>
</div>
<div class="bottom">
  <div class="sig"><b>@</b>HauntedCrusader</div>
  <div style="font-family:'Haunted Bevel Mono';font-size:22px;color:{FAINT}">Aa Bb 0123456789 Αα Ωω Жж Яя</div>
</div></body></html>"""


def weights():
    rows = ""
    for fam in ("Haunted Bevel", "Haunted Bevel Mono"):
        rows += f'<div class="label" style="margin:{0 if fam == "Haunted Bevel" else 40}px 0 14px">{fam}</div>'
        for w, n in ((400, "Regular"), (500, "Medium"), (600, "SemiBold"), (700, "Bold")):
            rows += (f'<div style="display:flex;gap:28px;align-items:baseline;border-top:1px solid {LINE};padding:12px 0">'
                     f'<span class="label" style="width:120px">{n} {w}</span>'
                     f'<span style="font-family:\'{fam}\';font-weight:{w};font-size:38px;white-space:nowrap">'
                     f'The forge never stops · Σιδηρουργείο · Кузница</span></div>')
    return BASE + rows + "</body></html>"


def characters():
    f = TTFont(WEB / "HauntedBevel-Regular.woff2")
    chars = sorted(u for u in f.getBestCmap()
                   if unicodedata.category(chr(u))[0] not in "CZM")
    groups = [
        ("Basic Latin", lambda u: u < 0x80),
        ("Latin-1 and Latin Extended", lambda u: 0x80 <= u < 0x300),
        ("Greek", lambda u: 0x370 <= u < 0x400),
        ("Cyrillic", lambda u: 0x400 <= u < 0x530),
        ("Punctuation, symbols, currencies", lambda u: u >= 0x2000 or 0x300 <= u < 0x370),
    ]
    body = ""
    for title, test in groups:
        cells = "".join(f'<span title="U+{u:04X}">{html.escape(chr(u))}</span>' for u in chars if test(u))
        body += (f'<div class="label" style="margin:28px 0 10px">{title}</div>'
                 f'<div style="display:grid;grid-template-columns:repeat(24,1fr);'
                 f'border-left:1px solid {LINE};border-top:1px solid {LINE}">{cells}</div>')
    css = (f"<style>div > span {{ display:flex;align-items:center;justify-content:center;height:48px;"
           f"font-size:28px;border-right:1px solid {LINE};border-bottom:1px solid {LINE}; }}</style>")
    return BASE + css + f'<div style="margin-top:-28px">{body}</div><div class="label" style="margin-top:20px">' \
        f'{len(chars)} characters · the same set in Haunted Bevel Mono</div></body></html>'


def mono():
    code = html.escape('''// Haunted Bevel Mono
const tools = await fetch("/api/tools").then((r) => r.json());

for (const tool of tools.filter((t) => t.free)) {
  console.log(`${tool.name.padEnd(24)} → ${tool.url}`);
}

// 0O 1lI|  {}[]()  <= >= != ===  ½ ¼  α β γ  ж я ғ  € ₽ ₿''')
    return BASE + f"""
<div class="frame"><pre style="font-family:'Haunted Bevel Mono';font-size:22px;line-height:1.6;color:{INK}">{code}</pre></div>
</body></html>"""


def main():
    DOC.mkdir(exist_ok=True)
    pages = {"haunted-bevel.png": banner(), "weights.png": weights(),
             "characters.png": characters(), "mono.png": mono()}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 200}, device_scale_factor=2)
        for name, source in pages.items():
            tmp = DOC / "_specimen.html"
            tmp.write_text(source, encoding="utf-8")
            page.goto(tmp.as_uri())
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(300)
            page.screenshot(path=str(DOC / name), full_page=True)
            tmp.unlink()
            print(f"  documentation/{name}")
        # social-preview.png: the same banner at exactly 1280 × 640 for
        # GitHub (Settings → Social preview)
        page1 = browser.new_page(viewport={"width": 1280, "height": 640}, device_scale_factor=1)
        tmp = DOC / "_specimen.html"
        tmp.write_text(banner(), encoding="utf-8")
        page1.goto(tmp.as_uri())
        page1.evaluate("document.fonts.ready")
        page1.wait_for_timeout(300)
        page1.screenshot(path=str(DOC / "social-preview.png"))
        tmp.unlink()
        print("  documentation/social-preview.png")
        browser.close()


if __name__ == "__main__":
    main()
