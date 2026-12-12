"""Tests des primitives géométriques (PLAN.md, section 4)."""

import math

import pytest

from triangulator.geometry import (
    convex_hull,
    in_circumcircle,
    orientation,
    triangle_area,
)


@pytest.mark.parametrize(
    ("a", "b", "c", "sign"),
    [
        ((0, 0), (1, 0), (0, 1), 1),
        ((0, 0), (0, 1), (1, 0), -1),
        ((0, 0), (1, 1), (2, 2), 0),
        ((0, 0), (0, 0), (1, 1), 0),
    ],
    ids=["trigo", "horaire", "alignes", "confondus"],
)
def test_orientation_sign(a, b, c, sign):
    """Le signe de l'orientation indique le sens de rotation."""
    result = orientation(a, b, c)
    assert (result > 0) - (result < 0) == sign


def test_orientation_value():
    """L'orientation vaut le produit vectoriel (deux fois l'aire signée)."""
    assert orientation((0, 0), (4, 0), (0, 3)) == 12


@pytest.mark.parametrize(
    ("a", "b", "c", "area"),
    [
        ((0, 0), (4, 0), (0, 3), 6.0),
        ((0, 0), (0, 3), (4, 0), 6.0),
        ((1, 1), (2, 2), (3, 3), 0.0),
        ((-1, -1), (1, -1), (0, 1), 2.0),
    ],
)
def test_triangle_area(a, b, c, area):
    """L'aire est positive quel que soit le sens, nulle si les points sont alignés."""
    assert triangle_area(a, b, c) == pytest.approx(area)


# Triangle rectangle : son cercle circonscrit a pour centre (1, 1) et rayon √2.
A, B, C = (0, 0), (2, 0), (0, 2)


@pytest.mark.parametrize(
    ("point", "inside"),
    [
        ((1, 1), True),
        ((1.5, 1.5), True),
        ((3, 3), False),
        ((-5, 0), False),
        ((2, 2), False),  # exactement sur le cercle
    ],
    ids=["centre", "interieur", "exterieur", "loin", "sur-le-cercle"],
)
def test_in_circumcircle(point, inside):
    """Un point est dans le cercle circonscrit seulement s'il est strictement dedans."""
    assert in_circumcircle(A, B, C, point) is inside


def test_in_circumcircle_does_not_depend_on_orientation():
    """Le résultat est le même pour `abc` et `acb`."""
    assert in_circumcircle(A, C, B, (1, 1)) is True
    assert in_circumcircle(A, C, B, (3, 3)) is False


def test_in_circumcircle_far_from_origin():
    """Le test reste correct avec de grandes coordonnées."""
    offset = 1e6
    a, b, c = ((x + offset, y + offset) for x, y in (A, B, C))
    assert in_circumcircle(a, b, c, (1 + offset, 1 + offset)) is True
    assert in_circumcircle(a, b, c, (3 + offset, 3 + offset)) is False


def _normalize_cycle(points):
    """Renvoie le cycle en commençant par son plus petit point."""
    start = points.index(min(points))
    return points[start:] + points[:start]


def test_convex_hull_square_with_interior_point():
    """Un point intérieur ne fait pas partie de l'enveloppe."""
    hull = convex_hull([(0, 0), (2, 0), (2, 2), (0, 2), (1, 1)])
    assert _normalize_cycle(hull) == [(0, 0), (2, 0), (2, 2), (0, 2)]


def test_convex_hull_is_counterclockwise():
    """L'enveloppe est donnée dans le sens trigonométrique."""
    hull = convex_hull([(0, 0), (0, 2), (2, 2), (2, 0)])
    for i in range(len(hull)):
        a, b, c = hull[i], hull[(i + 1) % len(hull)], hull[(i + 2) % len(hull)]
        assert (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0


def test_convex_hull_excludes_collinear_and_duplicate_points():
    """Les points alignés sur une arête et les doublons sont exclus."""
    hull = convex_hull([(0, 0), (1, 0), (2, 0), (2, 2), (0, 2), (0, 0), (2, 2)])
    assert _normalize_cycle(hull) == [(0, 0), (2, 0), (2, 2), (0, 2)]


@pytest.mark.parametrize(
    "points",
    [[], [(1, 1)], [(0, 0), (1, 1)]],
    ids=["vide", "un-point", "deux-points"],
)
def test_convex_hull_degenerate_inputs(points):
    """Avec moins de 3 points, l'enveloppe contient les points distincts."""
    assert sorted(convex_hull(points)) == sorted(points)


def test_convex_hull_regular_polygon_keeps_all_vertices():
    """Tous les sommets d'un polygone convexe sont sur l'enveloppe."""
    points = [
        (math.cos(2 * math.pi * k / 7), math.sin(2 * math.pi * k / 7)) for k in range(7)
    ]
    assert sorted(convex_hull(points)) == sorted(points)
