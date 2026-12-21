"""Box-drawing characters (U+2500–257F) and block elements (U+2580–259F) for
the Mono, so terminal interfaces (frames, tables, progress bars) can be
drawn in Haunted Bevel Mono.

Every glyph fills its cell exactly: from the left to the right edge of the
advance, and from the descender to the ascender of the line, so the lines of
one character meet the lines of the next, across and down. Light lines are
as thick as | , heavy lines twice that, and double lines are two light lines
one light line apart. The arcs (╭ ╮ ╯ ╰) are corners cut at 45°, as
everything in Haunted Bevel.

Most box characters are read from their Unicode names: "BOX DRAWINGS UP
LIGHT AND RIGHT DOWN HEAVY" is a light arm up and heavy arms to the right
and down. The double ones, whose lines must meet as two parallel lines, are
drawn from a table of segments.
"""

import unicodedata

from fontTools.ttLib import TTFont

from .geometry import Shape, bbox, intersect, polyline, rect, stroke, union
from .glyphs import GlyphReader, NewGlyphs

BOX = range(0x2500, 0x2580)
BLOCKS = range(0x2580, 0x25A0)
RANGES = (BOX, BLOCKS)

WEIGHT_WORDS = {"LIGHT": 1, "SINGLE": 1, "HEAVY": 2, "DOUBLE": 3}
DIRECTIONS = {
    "UP": ("up",),
    "DOWN": ("down",),
    "LEFT": ("left",),
    "RIGHT": ("right",),
    "VERTICAL": ("up", "down"),
    "HORIZONTAL": ("left", "right"),
}

# Double lines on a 5 × 5 grid: x 0 = left edge, 1 = centre − gap, 2 = centre,
# 3 = centre + gap, 4 = right edge (y the same, from the bottom up).
DOUBLE = {
    0x2550: ["01-41", "03-43"],
    0x2551: ["10-14", "30-34"],
    0x2552: ["23-43", "21-41", "20-23"],
    0x2553: ["10-12", "30-32", "12-42"],
    0x2554: ["10-13", "13-43", "30-31", "31-41"],
    0x2555: ["03-23", "01-21", "20-23"],
    0x2556: ["02-32", "10-12", "30-32"],
    0x2557: ["03-33", "30-33", "01-11", "10-11"],
    0x2558: ["21-24", "21-41", "23-43"],
    0x2559: ["12-14", "32-34", "12-42"],
    0x255A: ["11-14", "11-41", "33-34", "33-43"],
    0x255B: ["01-21", "03-23", "21-24"],
    0x255C: ["02-32", "12-14", "32-34"],
    0x255D: ["01-31", "31-34", "03-13", "13-14"],
    0x255E: ["20-24", "21-41", "23-43"],
    0x255F: ["10-14", "30-34", "32-42"],
    0x2560: ["10-14", "30-31", "31-41", "33-34", "33-43"],
    0x2561: ["20-24", "01-21", "03-23"],
    0x2562: ["10-14", "30-34", "02-12"],
    0x2563: ["30-34", "10-11", "01-11", "13-14", "03-13"],
    0x2564: ["03-43", "01-41", "20-21"],
    0x2565: ["02-42", "10-12", "30-32"],
    0x2566: ["03-43", "01-11", "10-11", "31-41", "30-31"],
    0x2567: ["01-41", "03-43", "23-24"],
    0x2568: ["02-42", "12-14", "32-34"],
    0x2569: ["01-41", "03-13", "13-14", "33-43", "33-34"],
    0x256A: ["01-41", "03-43", "20-24"],
    0x256B: ["10-14", "30-34", "02-42"],
    0x256C: ["01-11", "10-11", "03-13", "13-14", "31-41", "30-31", "33-43", "33-34"],
}

# Block elements: (x0, y0, x1, y1) as fractions of the cell, from the bottom left.
QUADRANTS = {
    "UPPER LEFT": (0, 0.5, 0.5, 1),
    "UPPER RIGHT": (0.5, 0.5, 1, 1),
    "LOWER LEFT": (0, 0, 0.5, 0.5),
    "LOWER RIGHT": (0.5, 0, 1, 0.5),
}
SHADES = {0x2591: 0.25, 0x2592: 0.5, 0x2593: 0.75}  # ░ ▒ ▓: the share of ink


def parse_arms(name: str) -> dict[str, int]:
    """{"up": 1, "right": 2…} from a box-drawing name (1 light, 2 heavy,
    3 double). A segment without a weight word takes the one before it."""
    words = name.removeprefix("BOX DRAWINGS ").split(" AND ")
    arms, weight = {}, 1
    for segment in words:
        tokens = segment.split()
        for token in tokens:
            if token in WEIGHT_WORDS:
                weight = WEIGHT_WORDS[token]
        for token in tokens:
            for direction in DIRECTIONS.get(token, ()):
                arms[direction] = weight
    return arms


class _Cell:
    def __init__(self, font: TTFont, width: int):
        read = GlyphReader(font)
        bar_of_pipe = bbox(read.contours("|"))
        self.light = bar_of_pipe[2] - bar_of_pipe[0]
        self.heavy = self.light * 2
        self.gap = self.light  # between the centres of a double line: one line apart
        os2 = font["OS/2"]
        self.x0, self.x1 = 0, width
        self.y0, self.y1 = os2.sTypoDescender, os2.sTypoAscender
        self.cx, self.cy = width / 2, (self.y0 + self.y1) / 2

    def grid(self, n: str) -> float:
        """x or y of a double-line grid line (0–4)."""
        return {"0": None, "1": -self.gap, "2": 0, "3": self.gap, "4": None}[n]

    # ---- single, heavy and mixed lines ----

    def arms(self, arms: dict[str, int], dashes: int = 0) -> Shape:
        thick = {1: self.light, 2: self.heavy}
        across_v = max([thick[arms[a]] for a in ("left", "right") if a in arms], default=0)
        across_h = max([thick[arms[a]] for a in ("up", "down") if a in arms], default=0)
        shape = []
        for arm, weight in arms.items():
            t = thick[weight]
            if arm in ("left", "right"):
                back = across_h / 2
                if arm == "left":
                    x0, x1 = self.x0, self.cx + back
                else:
                    x0, x1 = self.cx - back, self.x1
                shape += self._dashed(x0, self.cy - t / 2, x1, self.cy + t / 2, dashes, True)
            else:
                back = across_v / 2
                if arm == "down":
                    y0, y1 = self.y0, self.cy + back
                else:
                    y0, y1 = self.cy - back, self.y1
                shape += self._dashed(self.cx - t / 2, y0, self.cx + t / 2, y1, dashes, False)
        return shape

    def _dashed(self, x0, y0, x1, y1, dashes, horizontal) -> Shape:
        if not dashes:
            return [rect(x0, y0, x1, y1)]
        # n dashes per cell, each centred in its n-th, so they tile across cells
        start, end = (x0, x1) if horizontal else (y0, y1)
        step = (end - start) / dashes
        gap = step * 0.35
        out = []
        for i in range(dashes):
            a, b = start + i * step + gap / 2, start + (i + 1) * step - gap / 2
            out.append(rect(a, y0, b, y1) if horizontal else rect(x0, a, x1, b))
        return out

    # ---- double lines, arcs, diagonals ----

    def double(self, segments: list[str]) -> Shape:
        t = self.light
        shape = []
        for segment in segments:
            (ax, ay), (bx, by) = (segment[0], segment[1]), (segment[3], segment[4])
            xs = sorted([ax, bx])
            ys = sorted([ay, by])
            x0 = self._end(xs[0], self.cx, self.x0, -t / 2)
            x1 = self._end(xs[1], self.cx, self.x1, t / 2)
            y0 = self._end(ys[0], self.cy, self.y0, -t / 2)
            y1 = self._end(ys[1], self.cy, self.y1, t / 2)
            shape.append(rect(x0, y0, x1, y1))
        return shape

    def _end(self, n: str, centre: float, edge: float, half: float) -> float:
        """A grid line as a coordinate: the cell edge at 0 and 4, otherwise the
        line's position, widened by half a line so corners meet."""
        if n in "04":
            return edge
        return centre + self.grid(n) + half

    def arc(self, arms: tuple[str, str]) -> Shape:
        """╭ ╮ ╯ ╰: a corner cut at 45°."""
        r = (self.x1 - self.x0) * 0.3
        ends = {
            "up": (self.cx, self.y1),
            "down": (self.cx, self.y0),
            "left": (self.x0, self.cy),
            "right": (self.x1, self.cy),
        }
        near = {
            "up": (self.cx, self.cy + r),
            "down": (self.cx, self.cy - r),
            "left": (self.cx - r, self.cy),
            "right": (self.cx + r, self.cy),
        }
        a, b = arms
        line = stroke([ends[a], near[a], near[b], ends[b]], self.light)
        return intersect([line], [rect(self.x0, self.y0, self.x1, self.y1)])

    def diagonal(self, rising: bool) -> Shape:
        """╱ (rising) or ╲: corner to corner, cut at the cell's edges."""
        if rising:
            pts = [(self.x0, self.y0), (self.x1, self.y1)]
        else:
            pts = [(self.x0, self.y1), (self.x1, self.y0)]
        dx, dy = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
        long = [  # run past the corners, then cut at the cell
            (pts[0][0] - dx * 0.2, pts[0][1] - dy * 0.2),
            (pts[1][0] + dx * 0.2, pts[1][1] + dy * 0.2),
        ]
        return intersect(polyline(long, self.light), [rect(self.x0, self.y0, self.x1, self.y1)])

    # ---- blocks ----

    def block(self, x0, y0, x1, y1) -> Shape:
        w, h = self.x1 - self.x0, self.y1 - self.y0
        return [rect(self.x0 + x0 * w, self.y0 + y0 * h, self.x0 + x1 * w, self.y0 + y1 * h)]

    def shade(self, ink: float) -> Shape:
        """░ ▒ ▓: a pattern of square dots that tiles from cell to cell."""
        columns = 4
        w = (self.x1 - self.x0) / columns
        rows = max(2, round((self.y1 - self.y0) / w / 2) * 2)  # even, to tile down
        h = (self.y1 - self.y0) / rows
        shape = []
        for row in range(rows):
            for col in range(columns):
                x, y = self.x0 + col * w, self.y0 + row * h
                if ink == 0.5:
                    if (row + col) % 2 == 0:
                        shape.append(rect(x, y, x + w, y + h))
                elif ink == 0.25:
                    if row % 2 == 0 and col % 2 == 0:
                        shape.append(rect(x, y, x + w, y + h))
                elif not (row % 2 == 0 and col % 2 == 0):  # 0.75: the opposite of ░
                    shape.append(rect(x, y, x + w, y + h))
        return shape


def _block_shape(cell: _Cell, codepoint: int) -> Shape:
    name = unicodedata.name(chr(codepoint))
    if codepoint in SHADES:
        return cell.shade(SHADES[codepoint])
    if name == "FULL BLOCK":
        return cell.block(0, 0, 1, 1)
    numbers = {"ONE": 1, "THREE": 3, "FIVE": 5, "SEVEN": 7}
    words = name.split()
    if words[0] in ("UPPER", "LOWER", "LEFT", "RIGHT") and words[-1] == "BLOCK":
        if words[1] == "HALF":
            f = 0.5
        else:  # ONE EIGHTH, THREE QUARTERS…
            f = numbers[words[1]] / (8 if words[2].startswith("EIGHTH") else 4)
        return cell.block(
            *{
                "LOWER": (0, 0, 1, f),
                "UPPER": (0, 1 - f, 1, 1),
                "LEFT": (0, 0, f, 1),
                "RIGHT": (1 - f, 0, 1, 1),
            }[words[0]]
        )
    # QUADRANT …: the quarters named after "QUADRANT", joined by AND
    parts = name.removeprefix("QUADRANT ").split(" AND ")
    return [cell.block(*QUADRANTS[p])[0] for p in parts]  # quarters touch only at corners


def box_shape(cell: _Cell, codepoint: int) -> Shape:
    if codepoint in BLOCKS:
        return _block_shape(cell, codepoint)
    if codepoint in DOUBLE:
        return union(cell.double(DOUBLE[codepoint]))
    name = unicodedata.name(chr(codepoint))
    if "ARC" in name:
        arms = parse_arms(name.replace("ARC ", ""))
        return cell.arc(tuple(arms))
    if "DIAGONAL" in name:
        if "CROSS" in name:
            return union(cell.diagonal(True) + cell.diagonal(False))
        return cell.diagonal("UPPER RIGHT TO LOWER LEFT" in name)
    dashes = 0
    for word, n in (("DOUBLE DASH", 2), ("TRIPLE DASH", 3), ("QUADRUPLE DASH", 4)):
        if word in name:
            dashes = n
            name = name.replace(word + " ", "")
    return union(cell.arms(parse_arms(name), dashes))


def add_box_drawing(font: TTFont, width: int):
    """Add the box-drawing and block characters to a Mono font."""
    cell = _Cell(font, width)
    new = NewGlyphs()
    for block in RANGES:
        for codepoint in block:
            new.add(f"uni{codepoint:04X}", box_shape(cell, codepoint), width, codepoint)
    new.write(font)
