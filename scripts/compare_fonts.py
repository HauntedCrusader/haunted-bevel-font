"""Show what changed between two builds, letter by letter.

    python scripts/compare_fonts.py OLD NEW

OLD and NEW are two fonts, or two folders with fonts of the same names
(for example fonts/ttf and a folder built with `build.py --out`):

    python scripts/build.py --out /tmp/new
    python scripts/compare_fonts.py fonts/ttf /tmp/new/ttf
"""

import argparse
import sys
from pathlib import Path

from haunted_bevel.compare import compare_fonts


def pairs(old: Path, new: Path):
    if old.is_dir():
        for font in sorted(old.glob("*.ttf")):
            yield font, new / font.name
    else:
        yield old, new


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    args = parser.parse_args()
    changed = False
    for old, new in pairs(args.old, args.new):
        report = compare_fonts(old, new)
        if report:
            changed = True
            print(f"\n{old.name}: {len(report)} differences")
            for line in report:
                print(f"  {line}")
    if not changed:
        print("No differences.")
    sys.exit(1 if changed else 0)


if __name__ == "__main__":
    main()
