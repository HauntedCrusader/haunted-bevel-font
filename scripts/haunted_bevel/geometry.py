"""Polygon geometry for glyph outlines.

After chamfering, every outline in the font is made of straight lines, so the
whole build works on plain polygons:

- a *point* is ``(x, y)`` in font units (1000 per em, y up);
- a *contour* is a list of points, closed implicitly (the last point joins the
  first); clockwise contours are filled, counter-clockwise ones are holes;
- a *shape* is a list of contours (one glyph, or a part of one).

Functions here never change their arguments: they return new lists.
"""

import itertools
import math

import pathops

Point = tuple[float, float]
Contour = list[Point]
Shape = list[Contour]
Box = tuple[float, float, float, float]

SQRT2 = math.sqrt(2)


# ---------- measuring ----------


def bbox(shape: Shape) -> Box:
    """(x_min, y_min, x_max, y_max) of every point in the shape."""
    xs = [x for c in shape for x, _ in c]
    ys = [y for c in shape for _, y in c]
    return min(xs), min(ys), max(xs), max(ys)


def area(contour: Contour) -> float:
    """Signed area (shoelace formula): negative for clockwise contours."""
    n = len(contour)
    return (
        sum(
            contour[i][0] * contour[(i + 1) % n][1] - contour[(i + 1) % n][0] * contour[i][1]
            for i in range(n)
        )
        / 2
    )


def make_clockwise(contour: Contour) -> Contour:
    """The contour, reversed if needed so that it is clockwise (filled)."""
    return contour if area(contour) < 0 else list(reversed(contour))


def crossings_v(shape: Shape, x: float) -> list[float]:
    """y of every crossing between the outline and the vertical line at x, sorted."""
    ys = []
    for c in shape:
        for i in range(len(c)):
            (x0, y0), (x1, y1) = c[i], c[(i + 1) % len(c)]
            if (x0 - x) * (x1 - x) < 0:
                ys.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
    return sorted(ys)


def crossings_h(shape: Shape, y: float) -> list[float]:
    """x of every crossing between the outline and the horizontal line at y, sorted."""
    xs = []
    for c in shape:
        for i in range(len(c)):
            (x0, y0), (x1, y1) = c[i], c[(i + 1) % len(c)]
            if (y0 - y) * (y1 - y) < 0:
                xs.append(x0 + (x1 - x0) * (y - y0) / (y1 - y0))
    return sorted(xs)


def line_intersection(p: Point, d: Point, q: Point, e: Point) -> tuple[Point, float] | None:
    """Where the line p + t·d meets the line through q with direction e.

    Returns (point, t), or None when the lines are parallel.
    """
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-9:
        return None
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + t * d[0], p[1] + t * d[1]), t


# ---------- moving and reshaping ----------


def move(shape: Shape, dx: float = 0, dy: float = 0) -> Shape:
    return [[(x + dx, y + dy) for x, y in c] for c in shape]


def scale(shape: Shape, s: float, ox: float = 0, oy: float = 0) -> Shape:
    """Scale by s around (ox, oy)."""
    return [[(ox + (x - ox) * s, oy + (y - oy) * s) for x, y in c] for c in shape]


def scale_xy(shape: Shape, sx: float, sy: float, ox: float = 0, oy: float = 0) -> Shape:
    """Scale x by sx and y by sy around (ox, oy)."""
    return [[(ox + (x - ox) * sx, oy + (y - oy) * sy) for x, y in c] for c in shape]


def mirror_h(shape: Shape, axis: float) -> Shape:
    """Mirror left to right around the vertical line x = axis (stays clockwise)."""
    return [list(reversed([(2 * axis - x, y) for x, y in c])) for c in shape]


def mirror_v(shape: Shape, axis: float) -> Shape:
    """Mirror top to bottom around the horizontal line y = axis (stays clockwise)."""
    return [list(reversed([(x, 2 * axis - y) for x, y in c])) for c in shape]


def rotate(shape: Shape, degrees: float, cx: float, cy: float) -> Shape:
    """Rotate counter-clockwise by `degrees` around (cx, cy)."""
    a = math.radians(degrees)
    ca, sa = math.cos(a), math.sin(a)
    return [
        [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in c]
        for c in shape
    ]


def rotate180(shape: Shape, cx: float, cy: float) -> Shape:
    """Turn the shape upside down around (cx, cy) (exact: no trigonometry)."""
    return [[(2 * cx - x, 2 * cy - y) for x, y in c] for c in shape]


def slant(shape: Shape, k: float, y0: float) -> Shape:
    """Shear horizontally: x moves by k for every unit above y0."""
    return [[(x + (y - y0) * k, y) for x, y in c] for c in shape]


# ---------- emboldening ----------


def embolden(shape: Shape, d: float) -> Shape:
    """Offset every edge outwards by d. Very sharp corners are bevelled."""
    out = []
    for pts in shape:
        n = len(pts)
        res = []

        def edge(i, pts=pts, n=n):
            (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
            length = math.hypot(x1 - x0, y1 - y0) or 1
            nx, ny = -(y1 - y0) / length, (x1 - x0) / length
            return (x0 + nx * d, y0 + ny * d), (x1 - x0, y1 - y0), (nx, ny)

        for i in range(n):
            p1, d1, n1 = edge(i - 1)
            p2, d2, n2 = edge(i)
            den = d1[0] * d2[1] - d1[1] * d2[0]
            q = pts[i]
            if abs(den) < 1e-6:
                res.append((q[0] + n2[0] * d, q[1] + n2[1] * d))
                continue
            t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
            x, y = p1[0] + t * d1[0], p1[1] + t * d1[1]
            if math.hypot(x - q[0], y - q[1]) > 2.5 * abs(d):
                res.append((q[0] + n1[0] * d, q[1] + n1[1] * d))
                res.append((q[0] + n2[0] * d, q[1] + n2[1] * d))
            else:
                res.append((x, y))
        out.append(res)
    return out


def embolden_xy(shape: Shape, ax: float, ay: float) -> Shape:
    """Move every edge outwards: vertical edges by ax, horizontal edges by ay,
    slanted edges by a mix of the two (ax·|nx| + ay·|ny| along their normal)."""
    out = []
    for pts in shape:
        n = len(pts)
        res = []

        def edge(i, pts=pts, n=n):
            (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
            length = math.hypot(x1 - x0, y1 - y0) or 1
            nx, ny = -(y1 - y0) / length, (x1 - x0) / length
            d = ax * abs(nx) + ay * abs(ny)
            return (x0 + nx * d, y0 + ny * d), (x1 - x0, y1 - y0), (nx, ny), d

        for i in range(n):
            p1, d1, n1, e1 = edge(i - 1)
            p2, d2, n2, e2 = edge(i)
            den = d1[0] * d2[1] - d1[1] * d2[0]
            q = pts[i]
            if abs(den) < 1e-6:
                res.append((q[0] + n2[0] * e2, q[1] + n2[1] * e2))
                continue
            t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
            x, y = p1[0] + t * d1[0], p1[1] + t * d1[1]
            if math.hypot(x - q[0], y - q[1]) > 2.5 * max(ax, ay, 1):
                res.append((q[0] + n1[0] * e1, q[1] + n1[1] * e1))
                res.append((q[0] + n2[0] * e2, q[1] + n2[1] * e2))
            else:
                res.append((x, y))
        out.append(res)
    return out


def embolden_h(contour: Contour, d: float) -> Contour:
    """Move every edge of one clockwise contour outwards by d, horizontally only
    (stems get wider, bars keep their height)."""
    n = len(contour)
    out = []
    y_min, y_max = min(y for _, y in contour), max(y for _, y in contour)

    def shift(i):
        (_, y0), (_, y1) = contour[i], contour[(i + 1) % n]
        nx = -(y1 - y0)  # outward normal of a clockwise contour, y up
        return 0 if abs(nx) < 1e-6 else (d if nx > 0 else -d)

    for i in range(n):
        p_prev, p, p_next = contour[i - 1], contour[i], contour[(i + 1) % n]
        s1, s2 = shift(i - 1), shift(i)
        if s1 == s2:
            out.append((p[0] + s1, p[1]))
            continue
        # where the two shifted edges meet
        a0 = (p_prev[0] + s1, p_prev[1])
        a1 = (p[0] + s1, p[1])
        b0 = (p[0] + s2, p[1])
        b1 = (p_next[0] + s2, p_next[1])
        dx1, dy1 = a1[0] - a0[0], a1[1] - a0[1]
        dx2, dy2 = b1[0] - b0[0], b1[1] - b0[1]
        den = dx1 * dy2 - dy1 * dx2
        if abs(den) < 1e-9 or (abs(dy1) < 1e-6 and abs(dy2) < 1e-6):
            out.append((p[0] + (s1 or s2), p[1]))
            continue
        t = ((b0[0] - a0[0]) * dy2 - (b0[1] - a0[1]) * dx2) / den
        x, y = a0[0] + t * dx1, a0[1] + t * dy1
        turn = (p[0] - p_prev[0]) * (p_next[1] - p[1]) - (p[1] - p_prev[1]) * (p_next[0] - p[0])
        if abs(y - p[1]) <= 1:
            out.append((x, p[1]))
        elif turn > 0 and y_min < y < y_max:
            # the tip of a notch (a left turn on a clockwise contour): the
            # strokes beside it got wider, so it moves to where their new
            # edges meet (kept at its height, the edges crossed and left a
            # spur in the outline)
            out.append((x, y))
        else:
            out.append((p[0] + (s1 if abs(dy1) > abs(dy2) else s2), p[1]))
    return out


def snap45(shape: Shape, angle: float) -> Shape:
    """Redraw corner cuts at 45° after x and y were scaled by different amounts.

    Cuts that were at 45° now lie at about `angle` degrees. Each such cut
    between a horizontal and a vertical edge is redrawn at 45°, keeping its
    size; a cut between two parallel edges keeps its lower/left end.
    """

    def on_axis(p, q):
        return abs(p[0] - q[0]) < 1e-6 or abs(p[1] - q[1]) < 1e-6

    out = []
    for contour in shape:
        c = list(contour)
        n = len(c)
        new_c = list(c)
        for i in range(n):
            p0, p1, p2, p3 = c[i - 1], c[i], c[(i + 1) % n], c[(i + 2) % n]
            if on_axis(p1, p2) or not (on_axis(p0, p1) and on_axis(p2, p3)):
                continue
            a = math.degrees(math.atan2(abs(p2[1] - p1[1]), abs(p2[0] - p1[0])))
            if abs(a - angle) > 3:
                continue
            flat_before = abs(p0[1] - p1[1]) < 1e-6
            flat_after = abs(p2[1] - p3[1]) < 1e-6
            if flat_before == flat_after:
                # between two parallel edges: keep the lower/left end, move the other
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                if not flat_before:  # two verticals: make |dy| = |dx|
                    j = i if p1[1] > p2[1] else (i + 1) % n
                    other = p2 if j == i else p1
                    new_c[j] = (new_c[j][0], other[1] + abs(dx))
                else:
                    j = i if p1[0] > p2[0] else (i + 1) % n
                    other = p2 if j == i else p1
                    new_c[j] = (other[0] + abs(dy), new_c[j][1])
                continue
            corner = (p2[0], p1[1]) if flat_before else (p1[0], p2[1])
            size = (abs(p2[0] - p1[0]) + abs(p2[1] - p1[1])) / 2

            def step_toward(a, corner=corner, size=size):
                """The point `size` away from the corner, towards a."""
                dx, dy = a[0] - corner[0], a[1] - corner[1]
                length = math.hypot(dx, dy) or 1
                return (corner[0] + dx / length * size, corner[1] + dy / length * size)

            new_c[i] = step_toward(p0)
            new_c[(i + 1) % n] = step_toward(p3)
        out.append(new_c)
    return out


# ---------- building blocks ----------


def rect(x0, y0, x1, y1, bl=0, br=0, tr=0, tl=0) -> Contour:
    """Rectangle, clockwise, with its own 45° cut on each corner
    (bottom-left, bottom-right, top-right, top-left; 0 = sharp)."""
    pts = [
        (x0, y0 + bl),
        (x0, y1 - tl),
        (x0 + tl, y1),
        (x1 - tr, y1),
        (x1, y1 - tr),
        (x1, y0 + br),
        (x1 - br, y0),
        (x0 + bl, y0),
    ]
    out = []
    for p in pts:
        if not out or (abs(p[0] - out[-1][0]) > 1e-6 or abs(p[1] - out[-1][1]) > 1e-6):
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) < 1e-6 and abs(out[0][1] - out[-1][1]) < 1e-6:
        out.pop()
    return out


def counter(x0, y0, x1, y1, bl=0, br=0, tr=0, tl=0) -> Contour:
    """The same as rect(), counter-clockwise: a hole."""
    return list(reversed(rect(x0, y0, x1, y1, bl, br, tr, tl)))


def bar(x0, y0, x1, y1, cut) -> Contour:
    """Rectangle, clockwise, with the same 45° cut on all four corners
    (never more than 1/2.5 of its width or height)."""
    c = min(cut, (x1 - x0) / 2.5, (y1 - y0) / 2.5)
    return [
        (x0, y1 - c),
        (x0 + c, y1),
        (x1 - c, y1),
        (x1, y1 - c),
        (x1, y0 + c),
        (x1 - c, y0),
        (x0 + c, y0),
        (x0, y0 + c),
    ]


def square_ring(x0, y0, x1, y1, thickness, cut) -> Shape:
    """A chamfered square frame: the outer bar and its counter."""
    outer = bar(x0, y0, x1, y1, cut)
    inner = list(
        reversed(
            bar(
                x0 + thickness,
                y0 + thickness,
                x1 - thickness,
                y1 - thickness,
                max(cut - thickness * 0.4, 2),
            )
        )
    )
    return [outer, inner]


def _cut_right_angles(pts: list[Point], size: float) -> list[Point]:
    """Replace every right-angle joint of a polyline by a 45° cut of `size`."""
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, n = pts[i - 1], pts[i], pts[i + 1]
        u = (a[0] - b[0], a[1] - b[1])
        v = (n[0] - b[0], n[1] - b[1])
        lu, lv = math.hypot(*u), math.hypot(*v)
        if abs(u[0] * v[0] + u[1] * v[1]) < 1e-6 * lu * lv and min(lu, lv) > 2 * size:
            out += [
                (b[0] + u[0] / lu * size, b[1] + u[1] / lu * size),
                (b[0] + v[0] / lv * size, b[1] + v[1] / lv * size),
            ]
        else:
            out.append(b)
    out.append(pts[-1])
    return out


def stroke(pts: list[Point], width: float, chamfer: float = 0) -> Contour:
    """An open polyline drawn with a pen of `width`: straight ends and mitred
    (sharp) joints, which the 45° pass of the build cuts later. With
    `chamfer`, right-angle joints are cut at 45° right away."""
    if chamfer:
        pts = _cut_right_angles(pts, chamfer)
    h = width / 2

    def offset_segment(i, side):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        length = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / length * h * side, (x1 - x0) / length * h * side
        return (x0 + nx, y0 + ny), (x1 + nx, y1 + ny)

    def offset_line(side):
        segs = [offset_segment(i, side) for i in range(len(pts) - 1)]
        out = [segs[0][0]]
        for (a0, a1), (b0, b1) in itertools.pairwise(segs):
            d1 = (a1[0] - a0[0], a1[1] - a0[1])
            d2 = (b1[0] - b0[0], b1[1] - b0[1])
            den = d1[0] * d2[1] - d1[1] * d2[0]
            if abs(den) < 1e-9:
                out.append(a1)
                continue
            t = ((b0[0] - a0[0]) * d2[1] - (b0[1] - a0[1]) * d2[0]) / den
            out.append((a0[0] + t * d1[0], a0[1] + t * d1[1]))
        out.append(segs[-1][1])
        return out

    return make_clockwise(offset_line(1) + list(reversed(offset_line(-1))))


def polyline(pts: list[Point], width: float) -> Shape:
    """stroke() as a one-contour shape."""
    return [stroke(pts, width)]


# ---------- boolean operations (skia-pathops) ----------


def to_path(shape: Shape) -> pathops.Path:
    path = pathops.Path()
    pen = path.getPen()
    for c in shape:
        pen.moveTo(c[0])
        for q in c[1:]:
            pen.lineTo(q)
        pen.closePath()
    return path


def from_path(path: pathops.Path) -> Shape:
    """Contours of a path; degenerate ones (fewer than 3 points) are dropped."""
    shape, cur = [], None
    for verb, pts in path:
        if verb == pathops.PathVerb.MOVE:
            cur = [pts[0]]
        elif verb == pathops.PathVerb.LINE:
            cur.append(pts[0])
        elif verb == pathops.PathVerb.CLOSE:
            if cur and cur[0] == cur[-1]:
                cur.pop()
            if cur and len(cur) > 2:
                shape.append(cur)
            cur = None
    return shape


def _boolean(a: Shape, b: Shape, operation: pathops.PathOp) -> Shape:
    return from_path(pathops.op(to_path(a), to_path(b), operation, clockwise=True))


def intersect(a: Shape, b: Shape) -> Shape:
    """The parts of a that are inside b."""
    return _boolean(a, b, pathops.PathOp.INTERSECTION)


def subtract(a: Shape, b: Shape) -> Shape:
    """a with b cut out of it."""
    return _boolean(a, b, pathops.PathOp.DIFFERENCE)


def union(shape: Shape) -> Shape:
    """Merge overlapping contours into one clean outline."""
    path = to_path(shape)
    path.simplify(clockwise=True)
    return from_path(path)


def cut_stroke(p: Point, q: Point, width: float, clip: Box) -> Shape:
    """A stroke from p to q, run on past both ends and then clipped by the
    box `clip`: its ends are cut flush with the box's sides."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    length = math.hypot(dx, dy)
    run_on = width * 2
    p = (p[0] - dx / length * run_on, p[1] - dy / length * run_on)
    q = (q[0] + dx / length * run_on, q[1] + dy / length * run_on)
    return intersect(polyline([p, q], width), [rect(*clip)])
