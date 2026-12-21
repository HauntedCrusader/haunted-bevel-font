"""The polygon tools every glyph is drawn with."""

import math

import pytest

from haunted_bevel.geometry import (
    area,
    bar,
    bbox,
    counter,
    crossings_h,
    crossings_v,
    cut_stroke,
    embolden,
    intersect,
    make_clockwise,
    mirror_h,
    move,
    rect,
    rotate,
    rotate180,
    snap45,
    stroke,
    subtract,
    union,
)

SQUARE = [(0, 0), (0, 100), (100, 100), (100, 0)]  # clockwise (y up)


def is_clockwise(contour):
    return area(contour) < 0


def test_bbox_covers_every_contour():
    assert bbox([SQUARE, [(200, -50), (210, -50), (205, -40)]]) == (0, -50, 210, 100)


def test_make_clockwise_reverses_only_counter_clockwise_contours():
    assert make_clockwise(SQUARE) == SQUARE
    assert make_clockwise(list(reversed(SQUARE))) == SQUARE


def test_rect_cuts_each_corner_at_45_degrees():
    contour = rect(0, 0, 100, 50, bl=10, tr=5)
    assert is_clockwise(contour)
    assert len(contour) == 6  # two cut corners: 4 + 2 points
    assert (0, 10) in contour and (10, 0) in contour
    assert (100, 45) in contour and (95, 50) in contour


def test_counter_is_a_hole():
    assert not is_clockwise(counter(0, 0, 100, 50, 5, 5, 5, 5))


def test_bar_never_cuts_more_than_its_size_allows():
    contour = bar(0, 0, 100, 20, cut=50)  # the cut is limited to 20 / 2.5 = 8
    assert (0, 8) in contour and (8, 20) in contour


def test_stroke_has_the_pen_width():
    contour = stroke([(0, 0), (100, 0)], 10)
    assert is_clockwise(contour)
    assert bbox([contour]) == pytest.approx((0, -5, 100, 5))


def test_stroke_mitres_its_joints():
    contour = stroke([(0, 0), (100, 0), (100, 100)], 10)
    assert bbox([contour]) == pytest.approx((0, -5, 105, 100))


def test_crossings_are_sorted():
    shape = [SQUARE, list(reversed([(25, 25), (25, 75), (75, 75), (75, 25)]))]
    assert crossings_v(shape, 50) == [0, 25, 75, 100]
    assert crossings_h(shape, 50) == [0, 25, 75, 100]


def test_mirror_keeps_contours_clockwise():
    mirrored = mirror_h([SQUARE], 200)
    assert bbox(mirrored) == (300, 0, 400, 100)
    assert is_clockwise(mirrored[0])


def test_rotate180_is_exact():
    assert bbox(rotate180([SQUARE], 0, 0)) == (-100, -100, 0, 0)


def test_rotate_by_90_degrees():
    assert bbox(rotate([SQUARE], 90, 0, 0)) == pytest.approx((-100, 0, 0, 100))


def test_embolden_moves_every_edge_out():
    assert bbox(embolden([SQUARE], 10)) == pytest.approx((-10, -10, 110, 110))


def test_union_merges_overlapping_contours():
    merged = union([SQUARE, [(50, 0), (50, 100), (150, 100), (150, 0)]])
    assert len(merged) == 1
    assert bbox(merged) == (0, 0, 150, 100)


def test_subtract_and_intersect():
    right_half = [rect(50, -10, 200, 110)]
    assert bbox(subtract([SQUARE], right_half)) == (0, 0, 50, 100)
    assert bbox(intersect([SQUARE], right_half)) == (50, 0, 100, 100)


def test_cut_stroke_ends_flush_with_its_box():
    shape = cut_stroke((0, 0), (100, 100), 20, (0, 0, 100, 100))
    assert bbox(shape) == pytest.approx((0, 0, 100, 100))


def test_snap45_squares_a_stretched_cut():
    # a 45° cut, then the shape is stretched to twice its height
    cut = [(0, 0), (0, 90), (10, 100), (100, 100), (100, 0)]
    stretched = [[(x, y * 2) for x, y in cut]]
    angle = math.degrees(math.atan2(2, 1))
    snapped = snap45(stretched, angle)[0]
    (x0, y0), (x1, y1) = snapped[1], snapped[2]
    assert abs(x1 - x0) == pytest.approx(abs(y1 - y0))


def test_move_returns_new_lists():
    shape = [list(SQUARE)]
    moved = move(shape, 10, 0)
    assert shape[0] == SQUARE
    assert moved[0][0] == (10, 0)
