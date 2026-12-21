"""Check the built fonts with fontbakery (the "universal" profile).

    pip install -r requirements-dev.txt
    python scripts/check_fonts.py               # reports in fontbakery-report/
    python scripts/check_fonts.py --out DIR

Each family is checked on its own (checking both together makes fontbakery
see one family with two names). Fails (exit code 1) on any FAIL, FATAL or
ERROR; warnings are listed but do not fail. An HTML report per family is
written to the report folder.

Warnings that are expected, and why:
- alt_caron: ď ľ ť draw the caron as an apostrophe, in the outline itself.
- contour_count: chamfered and redrawn letters (square dots, the 45° comma…)
  have other contour counts than the usual drawings.
- gpos_kerning_info: there is no kerning (a choice of the design, as in Rajdhani).
- opentype/monospace (Mono): the combining marks have no width, so hmtx has
  two widths, 0 and the cell.
"""

import argparse
import subprocess
import sys
from pathlib import Path

from haunted_bevel.config import FAMILIES, FONTS, ROOT

# Checks left out, and why:
EXCLUDED = [
    "fontdata_namecheck",  # asks an online service if the name is taken: not a font problem
]


def check(family_prefix: str, report: Path) -> int:
    fonts = sorted(str(p) for p in (FONTS / "ttf").glob(f"{family_prefix}-*.ttf"))
    command = [
        sys.executable,
        "-m",
        "fontbakery",
        "check-universal",
        "--succinct",
        "--no-progress",
        "--loglevel",
        "WARN",
        "--error-code-on",
        "FAIL",
        "--html",
        str(report),
    ]
    for check_id in EXCLUDED:
        command += ["--exclude-checkid", check_id]
    return subprocess.run([*command, *fonts], check=False).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "fontbakery-report",
        help="folder for the HTML reports (default: fontbakery-report/)",
    )
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    failed = []
    for family in FAMILIES:
        print(f"\n== {family.name}", flush=True)
        if check(family.file_prefix, out / f"{family.file_prefix}.html") != 0:
            failed.append(family.name)
    if failed:
        sys.exit(f"\nfontbakery found problems in: {', '.join(failed)}")
    print("\nfontbakery: no FAIL, FATAL or ERROR")


if __name__ == "__main__":
    main()
