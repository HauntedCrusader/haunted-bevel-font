"""Rounded corners become straight 45° cuts."""

import math

from fontTools.pens.recordingPen import RecordingPen

from haunted_bevel.chamfer import ChamferPen, _square


def draw_rounded_corner(pen):
    """A square whose top-right corner is a quadratic curve of radius 100."""
    pen.moveTo((0, 0))
    pen.lineTo((0, 400))
    pen.lineTo((300, 400))
    pen.qCurveTo((400, 400), (400, 300))
    pen.lineTo((400, 0))
    pen.closePath()


def test_curves_become_straight_lines():
    recording = RecordingPen()
    draw_rounded_corner(ChamferPen(recording, 0.5))
    operators = [operator for operator, _ in recording.value]
    assert "qCurveTo" not in operators
    points = [args[0] for operator, args in recording.value if operator == "lineTo"]
    # half of the curve becomes the cut: from (350, 400) to (400, 350)
    assert (350, 400) in points
    assert (400, 350) in points


def test_square_makes_a_cut_exactly_45_degrees():
    stem = 80
    # a 30° cut on the top-right corner
    contour = [(0, 0), (0, 400), (340, 400), (400, 365), (400, 0)]
    squared, changed = _square(contour, stem)
    assert changed
    cut = [
        (p, q)
        for p, q in zip(squared, squared[1:] + squared[:1], strict=True)
        if p[0] != q[0] and p[1] != q[1]
    ]
    assert len(cut) == 1
    (x0, y0), (x1, y1) = cut[0]
    assert math.isclose(abs(x1 - x0), abs(y1 - y0), abs_tol=1)
