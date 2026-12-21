"""Build Haunted Bevel and Haunted Bevel Mono from Rajdhani.

    pip install -r requirements.txt
    python scripts/build.py              # writes fonts/ttf/ and fonts/webfonts/
    python scripts/build.py --out DIR    # writes DIR/ttf/ and DIR/webfonts/

Every weight goes through the same steps (haunted_bevel/pipeline.py): remove
Rajdhani's hinting, chamfer every rounded corner, redraw accents and
punctuation, add the missing Latin characters, Greek and Cyrillic, drop
Devanagari, (Mono) make every glyph the same width, clean up, set the names,
then autohint with ttfautohint. Each weight's italic is the finished upright
slanted 10° (haunted_bevel/italic.py). The build is reproducible: the same
sources always give the same bytes.
"""

import argparse
from pathlib import Path

from haunted_bevel.config import FONTS
from haunted_bevel.pipeline import build_all


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--out",
        type=Path,
        default=FONTS,
        help="folder for ttf/ and webfonts/ (default: fonts/)",
    )
    build_all(parser.parse_args().out)


if __name__ == "__main__":
    main()
