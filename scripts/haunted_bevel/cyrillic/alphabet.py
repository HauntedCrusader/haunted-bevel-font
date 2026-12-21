"""Draw the Cyrillic letters listed in letters.toml.

letters.toml says, for each letter, which builder draws it, its sidebearings
and its accent; this module only reads the file and follows it. The glyphs
enter the font in the order of the file.
"""

import tomllib
from pathlib import Path

from fontTools.ttLib import TTFont

from ..geometry import Shape, bbox, move, union
from ..glyphs import NewGlyphs
from .capitals import BasicCapitals
from .extended import ExtendedCapitals
from .lowercase import LowercaseForms
from .parts import Parts
from .supplement import SupplementCapitals

LETTERS = Path(__file__).with_name("letters.toml")

# named sidebearings (see letters.toml) → Metrics attributes
SIDEBEARINGS = {
    "stem": "sb_stem",
    "round": "sb_round",
    "bowl": "sb_bowl",
    "diagonal": "sb_diagonal",
    "bar": "sb_bar",
    "open": "sb_open",
    "leg": "sb_leg",
    "top": "sb_top",
}


def codepoint(key: str) -> int:
    """A letters.toml key: the letter itself, or "U+0483"."""
    return int(key[2:], 16) if key.startswith("U+") else ord(key)


def load_letters(path: Path = LETTERS) -> dict[str, dict]:
    with path.open("rb") as f:
        return tomllib.load(f)


class Letters(LowercaseForms, SupplementCapitals, ExtendedCapitals, BasicCapitals, Parts):
    """Every builder and the measurements they use, for one weight."""

    def __init__(self, font: TTFont):
        super().__init__(font)
        self.new = NewGlyphs()
        self.made: dict[str, tuple[Shape, float, float]] = {}  # letter -> (shape, left, right)

    # ---- reading letters.toml ----

    def builder(self, letter: str, name: str):
        try:
            return getattr(self, name)
        except AttributeError:
            raise ValueError(f"letters.toml: {letter}: there is no builder {name!r}") from None

    def sidebearing(self, spec: str) -> float:
        """ "stem", "lsb:3", "stem*0.55*lower"… (see letters.toml)."""
        name, *factors = spec.split("*")
        if name.startswith("lsb:"):
            value = self.read.lsb(name[4:])
        elif name.startswith("rsb:"):
            value = self.read.rsb(name[4:])
        else:
            value = getattr(self, SIDEBEARINGS[name])
        for factor in factors:
            value = value * (self.lower if factor == "lower" else float(factor))
        return value

    def sides(self, letter: str, spec: dict) -> tuple[float, float]:
        if "left" in spec:
            return self.sidebearing(spec["left"]), self.sidebearing(spec["right"])
        _, left, right = self.made[spec["base"]]  # an accented letter: the base letter's
        return left, right

    # ---- adding glyphs ----

    def add(
        self, letter: str, shape: Shape, left: float, right: float, unaccented: Shape | None = None
    ) -> Shape:
        """Add a letter with these sidebearings; returns its final shape. The
        sidebearings are measured on the letter without its accent, so an
        accent wider than the letter (the double acute of Ӳ) overhangs
        instead of pushing the letter aside."""
        shape = union(shape)
        b = bbox(unaccented or shape)
        shape = move(shape, left - b[0], 0)
        width = round(b[2] - b[0] + left + right)
        cp = codepoint(letter)
        self.new.add(f"uni{cp:04X}", shape, width, cp)
        self.made[letter] = (shape, left, right)
        return shape

    def lowercase_args(self) -> tuple[float, float]:
        """(depth, upturn) for drawing a lowercase letter with a capital's
        builder (the small capital is scaled down afterwards)."""
        return self.tail_depth_l / self.small_y, self.upturn_l / self.small_y

    def draw(self, letter: str, spec: dict, capital: bool) -> Shape:
        """The shape a letters.toml line describes."""
        if "build" in spec:
            build = self.builder(letter, spec["build"])
            shape = build(self.tail_depth, self.upturn) if capital else build()
        elif "small_cap" in spec:
            shape = self.small_cap(self.builder(letter, spec["small_cap"])(*self.lowercase_args()))
        elif "small_cap_latin" in spec:
            shape = self.small_cap(self.contours(spec["small_cap_latin"]))
        elif "base" in spec:
            shape = [list(c) for c in self.made[spec["base"]][0]]
        else:
            shape = self.contours(spec["latin"])
        if "accent" in spec:
            if "build" in spec:
                shape = union(shape)
            shape = self.with_accent(shape, spec["accent"])
        return shape

    def add_line(self, letter: str, spec: dict, capital: bool):
        unaccented = None
        if "accent" in spec:
            plain = {k: v for k, v in spec.items() if k != "accent"}
            unaccented = self.draw(letter, plain, capital)
        shape = self.draw(letter, spec, capital)
        self.add(letter, shape, *self.sides(letter, spec), unaccented)

    def add_small_cap_of(self, capital: str, spec: dict):
        """The lowercase of a capital, drawn as its small capital."""
        lowercase = chr(ord(capital) + 1)
        shape = unaccented = self.small_cap(
            self.builder(capital, spec["build"])(*self.lowercase_args())
        )
        if "accent" in spec:
            shape = self.with_accent(union(shape), spec["accent"] + "_l")
        left, right = self.sides(capital, spec)
        self.add(lowercase, shape, left * self.lower, right * self.lower, unaccented)

    # ---- the sections, in order ----

    def build_all(self, letters: dict[str, dict]):
        for section in ("capitals", "lowercase"):
            for letter, spec in letters[section].items():
                self.add_line(letter, spec, capital=section == "capitals")

        own = letters["extended_lowercase"]
        same_as_latin = letters["same_as_latin"]
        for letter, spec in letters["extended"].items():
            self.add_line(letter, spec, capital=True)
        for letter, spec in letters["extended"].items():
            lowercase = chr(ord(letter) + 1)
            if lowercase not in own and lowercase not in same_as_latin:
                self.add_small_cap_of(letter, spec)
        for letter, spec in own.items():
            self.add_line(letter, spec, capital=False)

        for letter, spec in letters["signs"].items():
            self.add_line(letter, spec, capital=False)
        for key, spec in letters["marks"].items():
            cp = codepoint(key)
            shape = union(self.builder(key, spec["build"])())
            self.new.add(f"uni{cp:04X}", shape, 0, cp)  # no width, not moved

        own = letters["supplement_lowercase"]
        for letter, spec in letters["supplement"].items():
            self.add_line(letter, spec, capital=True)
            lowercase = chr(ord(letter) + 1)
            if lowercase in own:
                self.add_line(lowercase, own[lowercase], capital=False)
            else:
                self.add_small_cap_of(letter, spec)

        for letter, latin in same_as_latin.items():
            self.new.map(codepoint(letter), self.read.name(latin))


def add_cyrillic(font: TTFont):
    """Add the Cyrillic block and the Cyrillic Supplement."""
    letters = Letters(font)
    letters.build_all(load_letters())
    letters.new.write(font)
