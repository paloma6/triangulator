"""Tests des outils de test eux-mêmes.

`assert_valid_triangulation` sert d'oracle à tous les tests de
triangulation : on vérifie ici qu'il accepte des triangulations correctes et
qu'il détecte bien les erreurs. Ces tests passent sans implémentation.
"""

import pytest

from tests.helpers import (
    assert_valid_triangulation,
    f32,
    pack_point_set,
    random_points,
    unpack_triangles,
)

SQUARE = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
SQUARE_CENTER = [*SQUARE, (0.5, 0.5)]


def test_accepts_valid_triangulation():
    """Une triangulation correcte du carré est acceptée."""
    assert_valid_triangulation(SQUARE, [(0, 1, 2), (0, 2, 3)])


def test_accepts_square_with_center():
    """Une triangulation correcte du carré avec centre est acceptée."""
    assert_valid_triangulation(
        SQUARE_CENTER, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    )


def test_accepts_very_thin_valid_triangle():
    """Un triangle très fin mais non plat n'est pas pris pour un triangle plat.

    Régression : l'oracle utilisait une tolérance relative à la taille du
    nuage et rejetait à tort ce genre de triangle.
    """
    assert_valid_triangulation([(0.0, 0.0), (1000.0, 0.0), (500.0, 1e-6)], [(0, 1, 2)])


def test_accepts_empty_result_for_collinear_points():
    """Aucun triangle pour des points alignés est accepté."""
    assert_valid_triangulation([(0.0, 0.0), (1.0, 1.0), (2.0, 2.0)], [])


@pytest.mark.parametrize(
    ("points", "triangles"),
    [
        (SQUARE, [(0, 1, 2)]),  # point 3 non utilisé, aire incomplète
        (SQUARE, [(0, 1, 2), (0, 2, 4)]),  # indice hors limites
        (SQUARE, [(0, 1, 1), (0, 2, 3)]),  # sommet répété
        (SQUARE, [(0, 1, 2), (0, 2, 3), (1, 2, 3)]),  # chevauchement
        (SQUARE, [(0, 1, 3), (1, 2, 3), (0, 1, 2)]),  # chevauchement
        (SQUARE_CENTER, [(0, 1, 2), (0, 2, 3)]),  # centre non utilisé
        ([(0.0, 0.0), (1.0, 1.0), (2.0, 2.0)], [(0, 1, 2)]),  # triangle plat
        (SQUARE, [(0, 1, 2.0), (0, 2, 3)]),  # indice non entier
    ],
)
def test_rejects_invalid_triangulation(points, triangles):
    """Les triangulations incorrectes sont détectées."""
    with pytest.raises(AssertionError):
        assert_valid_triangulation(points, triangles)


def test_rejects_non_delaunay_triangulation():
    """Une triangulation valide mais non Delaunay est détectée si demandé."""
    points = [(0.0, 0.0), (2.0, -0.2), (4.0, 0.0), (2.0, 3.0)]
    bad = [(0, 1, 2), (0, 2, 3)]  # diagonale 0-2 alors que 1-3 est attendue
    assert_valid_triangulation(points, bad, check_delaunay=False)
    with pytest.raises(AssertionError):
        assert_valid_triangulation(points, bad)


def test_reference_codec_round_trip():
    """Le codec de référence des tests est cohérent avec lui-même."""
    points = random_points(10)
    data = (
        pack_point_set(points)
        + b"\x01\x00\x00\x00"
        + bytes([0, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0])
    )
    assert unpack_triangles(data) == (points, [(0, 1, 2)])


def test_random_points_are_reproducible_and_float32():
    """Les jeux aléatoires sont reproductibles et en précision float 32."""
    assert random_points(20, seed=3) == random_points(20, seed=3)
    assert all(f32(x) == x and f32(y) == y for x, y in random_points(20, seed=3))
