"""Tests de l'algorithme de triangulation (PLAN.md, section 4).

Plusieurs triangulations valides existent pour un même ensemble de points :
on vérifie donc des propriétés (`assert_valid_triangulation`) plutôt qu'une
liste figée de triangles.
"""

import math
import random

import pytest

from tests.helpers import (
    assert_valid_triangulation,
    grid,
    random_points,
    regular_polygon,
    round_points,
)
from triangulator.triangulation import GHOST, _Mesh, triangulate

SQUARE = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


@pytest.mark.parametrize(
    "points",
    [[], [(0.0, 0.0)], [(0.0, 0.0), (1.0, 1.0)]],
    ids=["zero-point", "un-point", "deux-points"],
)
def test_less_than_three_points_gives_no_triangle(points):
    """Avec moins de 3 points, il n'y a aucun triangle (et pas d'erreur)."""
    assert triangulate(points) == []


@pytest.mark.parametrize(
    "points",
    [
        [(0.0, 0.0), (1.0, 1.0), (2.0, 2.0)],
        [(float(i), 0.0) for i in range(10)],
        [(0.0, float(i)) for i in range(10)],
        [(1.0, 1.0)] * 5,
    ],
    ids=["trois-alignes", "horizontal", "vertical", "tous-confondus"],
)
def test_collinear_points_give_no_triangle(points):
    """Des points tous alignés (ou confondus) ne forment aucun triangle."""
    assert triangulate(points) == []


def test_three_points_give_one_triangle():
    """Trois points non alignés forment exactement un triangle."""
    triangles = triangulate([(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)])
    assert len(triangles) == 1
    assert sorted(triangles[0]) == [0, 1, 2]


def test_square_gives_two_triangles():
    """Un carré donne deux triangles."""
    triangles = triangulate(SQUARE)
    assert len(triangles) == 2
    assert_valid_triangulation(SQUARE, triangles)


def test_square_with_center_gives_four_triangles():
    """Un carré avec son centre donne quatre triangles autour du centre."""
    points = [*SQUARE, (0.5, 0.5)]
    triangles = triangulate(points)
    assert len(triangles) == 4
    assert all(4 in tri for tri in triangles)
    assert_valid_triangulation(points, triangles)


@pytest.mark.parametrize("n", [5, 8, 20])
def test_regular_polygon(n):
    """Un polygone convexe à n sommets (cocycliques) donne n - 2 triangles."""
    points = regular_polygon(n)
    triangles = triangulate(points)
    assert len(triangles) == n - 2
    assert_valid_triangulation(points, triangles)


def test_duplicate_points_are_used_once():
    """Les doublons n'empêchent pas une triangulation valide."""
    points = [*SQUARE, (0.0, 0.0), (1.0, 1.0), (0.5, 0.5), (0.5, 0.5)]
    assert_valid_triangulation(points, triangulate(points))


def test_point_on_hull_edge():
    """Un point au milieu d'une arête de l'enveloppe est bien utilisé."""
    points = [*SQUARE, (0.5, 0.0)]
    triangles = triangulate(points)
    assert len(triangles) == 3
    assert_valid_triangulation(points, triangles)


@pytest.mark.parametrize(("width", "height"), [(2, 3), (5, 5), (10, 4)])
def test_regular_grid(width, height):
    """Une grille (nombreux points alignés et cocycliques) est bien triangulée."""
    points = grid(width, height)
    triangles = triangulate(points)
    assert len(triangles) == 2 * (width - 1) * (height - 1)
    assert_valid_triangulation(points, triangles)


@pytest.mark.parametrize(
    ("step", "origin"),
    [(1.0, (1e6, 1e6)), (1e-3, (0.0, 0.0)), (1.0, (-1e6, 1e6))],
    ids=["loin-origine", "tres-proches", "coordonnees-negatives"],
)
def test_numerical_robustness(step, origin):
    """La triangulation reste valide loin de l'origine ou avec des points proches."""
    points = [
        *grid(4, 4, step=step, origin=origin),
        (origin[0] + 1.5 * step, origin[1] + 0.5 * step),
    ]
    assert_valid_triangulation(points, triangulate(points))


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("n", [10, 50, 200])
def test_random_points(n, seed):
    """Des nuages de points aléatoires donnent une triangulation de Delaunay valide."""
    points = random_points(n, seed=seed)
    assert_valid_triangulation(points, triangulate(points))


@pytest.mark.parametrize("distribution", ["circle", "clustered"])
def test_other_distributions(distribution):
    """Les distributions particulières (sur un cercle, en amas) sont bien gérées."""
    points = random_points(100, seed=1, distribution=distribution)
    assert_valid_triangulation(points, triangulate(points))


def test_input_order_does_not_change_triangle_count():
    """Mélanger les points ne change pas le nombre de triangles."""
    points = random_points(60, seed=7)
    shuffled = points[:]
    random.Random(0).shuffle(shuffled)
    triangles = triangulate(shuffled)
    assert len(triangles) == len(triangulate(points))
    assert_valid_triangulation(shuffled, triangles)


def test_input_is_not_modified():
    """La liste de points passée en entrée n'est pas modifiée."""
    points = random_points(20, seed=2)
    copy = list(points)
    triangulate(points)
    assert points == copy


def test_result_is_a_list_of_int_triplets():
    """Le résultat est une liste de triplets d'entiers."""
    triangles = triangulate(SQUARE)
    assert isinstance(triangles, list)
    assert all(len(t) == 3 and all(type(i) is int for i in t) for t in triangles)


# --- Cas difficiles ajoutés pendant l'implémentation ------------------------
# Ces formes ont révélé deux problèmes : des triangles manquants au bord d'une
# enveloppe presque plate (limite du « super-triangle », remplacé par un
# sommet fantôme à l'infini) et une tolérance trop stricte de l'oracle, qui
# prenait des triangles très fins mais valides pour des triangles plats.


def _thin_rectangle() -> list[tuple[float, float]]:
    """Renvoie des points dans un rectangle 1000 x 0,01."""
    rng = random.Random(1)
    return round_points(
        [(rng.uniform(0, 1000), rng.uniform(0, 0.01)) for _ in range(150)]
    )


def _flat_arc() -> list[tuple[float, float]]:
    """Renvoie des points sur un arc de cercle presque plat, plus un point dessous."""
    arc = [(1e4 * math.cos(t / 1e5), 1e4 * math.sin(t / 1e5)) for t in range(100)]
    return round_points([*arc, (9999.0, 0.5)])


def _noisy_grid() -> list[tuple[float, float]]:
    """Renvoie une grille dont les abscisses sont très légèrement bruitées."""
    rng = random.Random(2)
    return round_points(
        [(i + rng.uniform(-1e-6, 1e-6), float(j)) for i in range(12) for j in range(12)]
    )


def _distant_clusters() -> list[tuple[float, float]]:
    """Renvoie deux petits amas de points très éloignés l'un de l'autre."""
    rng = random.Random(3)
    left = [(rng.gauss(0, 1), rng.gauss(0, 1)) for _ in range(60)]
    right = [(rng.gauss(1e5, 1), rng.gauss(0, 1)) for _ in range(60)]
    return round_points(left + right)


def _cross() -> list[tuple[float, float]]:
    """Renvoie deux droites de points qui se croisent (beaucoup d'alignements)."""
    horizontal = [(float(i), 0.0) for i in range(-15, 16)]
    vertical = [(0.0, float(j)) for j in range(-15, 16) if j]
    return horizontal + vertical


def _parabola() -> list[tuple[float, float]]:
    """Renvoie des points sur une parabole (enveloppe convexe presque plate)."""
    return round_points([(float(x), x * x / 1000) for x in range(-75, 75)])


@pytest.mark.parametrize(
    "make_points",
    [_thin_rectangle, _flat_arc, _noisy_grid, _distant_clusters, _cross, _parabola],
    ids=[
        "rectangle-fin",
        "arc-plat",
        "grille-bruitee",
        "amas-eloignes",
        "croix",
        "parabole",
    ],
)
def test_difficult_shapes(make_points):
    """Les formes presque dégénérées donnent une triangulation de Delaunay valide."""
    points = make_points()
    assert_valid_triangulation(points, triangulate(points))


# --- Recherche de secours ----------------------------------------------------


@pytest.mark.parametrize(
    "point",
    [(0.25, 0.25), (0.5, 0.0), (5.0, 5.0), (-1.0, 0.5)],
    ids=["interieur", "sur-une-arete", "exterieur", "exterieur-autre-cote"],
)
def test_locate_falls_back_to_exhaustive_search(point):
    """Si la marche est interrompue, la recherche complète trouve un triangle.

    Ce chemin ne sert qu'en cas de marche qui ne termine pas (erreurs
    d'arrondi) : on le force en limitant la marche à 0 pas.
    """
    mesh = _Mesh([(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)], (0, 1, 2))
    triangle_id = mesh._locate(point, max_steps=0)
    assert mesh._in_circle(mesh.triangles[triangle_id], point)


def test_mesh_starts_with_one_real_triangle_and_three_ghosts():
    """La triangulation initiale a un triangle réel et trois triangles fantômes."""
    mesh = _Mesh([(0.0, 0.0), (0.0, 1.0), (1.0, 0.0)], (0, 1, 2))
    assert len(mesh.real_triangles()) == 1
    assert sum(GHOST in t for t in mesh.triangles.values()) == 3
