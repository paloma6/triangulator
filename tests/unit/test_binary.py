"""Tests du codec binaire `PointSet` / `Triangles` (PLAN.md, section 3)."""

import math
import struct

import pytest

from tests.helpers import f32, pack_point_set, random_points, unpack_triangles
from triangulator.binary import (
    InvalidPointSetError,
    InvalidTrianglesError,
    decode_point_set,
    decode_triangles,
    encode_point_set,
    encode_triangles,
)

# Un point (1.5, -2.0) écrit octet par octet, en little-endian.
ONE_POINT_BYTES = (
    b"\x01\x00\x00\x00"  # N = 1
    b"\x00\x00\xc0\x3f"  # X = 1.5
    b"\x00\x00\x00\xc0"  # Y = -2.0
)

SQUARE = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


# --- Décodage d'un PointSet ------------------------------------------------


def test_decode_empty_point_set():
    """Un PointSet de 0 point se décode en liste vide."""
    assert decode_point_set(b"\x00\x00\x00\x00") == []


def test_decode_handcrafted_point():
    """Le décodage suit exactement le format décrit (little-endian)."""
    assert decode_point_set(ONE_POINT_BYTES) == [(1.5, -2.0)]


@pytest.mark.parametrize(
    "points",
    [
        [(0.0, 0.0)],
        [(-1.0, -2.5), (3.25, 4.0)],
        [(0.0, -0.0), (1e30, -1e30), (1e-30, -1e-30)],
        [(float(i), float(-i)) for i in range(100)],
    ],
    ids=["un-point", "negatifs", "extremes", "cent-points"],
)
def test_decode_various_point_sets(points):
    """Les coordonnées positives, négatives et extrêmes sont bien relues."""
    expected = [(f32(x), f32(y)) for x, y in points]
    assert decode_point_set(pack_point_set(points)) == expected


def test_decode_preserves_point_order():
    """L'ordre des points est conservé (les indices des triangles en dépendent)."""
    points = [(3.0, 3.0), (1.0, 1.0), (2.0, 2.0)]
    assert decode_point_set(pack_point_set(points)) == points


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\x01\x00",
        b"\x02\x00\x00\x00" + struct.pack("<ff", 1.0, 2.0),
        pack_point_set([(1.0, 2.0)]) + b"\x00",
        b"\x01\x00\x00\x00" + struct.pack("<f", 1.0),
        b"\xff\xff\xff\xff",
    ],
    ids=[
        "vide",
        "en-tete-incomplet",
        "points-manquants",
        "octets-en-trop",
        "point-tronque",
        "N-enorme",
    ],
)
def test_decode_rejects_malformed_data(data):
    """Des octets incohérents avec le format sont refusés."""
    with pytest.raises(InvalidPointSetError):
        decode_point_set(data)


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
@pytest.mark.parametrize("coordinate", ["x", "y"])
def test_decode_rejects_non_finite_coordinates(bad, coordinate):
    """Les coordonnées NaN ou infinies sont refusées."""
    point = (bad, 0.0) if coordinate == "x" else (0.0, bad)
    with pytest.raises(InvalidPointSetError):
        decode_point_set(pack_point_set([(1.0, 1.0), point]))


def test_invalid_point_set_error_is_a_value_error():
    """L'erreur de décodage est une `ValueError` (attrapable de façon générique)."""
    assert issubclass(InvalidPointSetError, ValueError)


# --- Encodage d'un PointSet ------------------------------------------------


def test_encode_empty_point_set():
    """Un ensemble vide s'encode sur 4 octets nuls."""
    assert encode_point_set([]) == b"\x00\x00\x00\x00"


def test_encode_handcrafted_point():
    """L'encodage produit exactement les octets attendus."""
    assert encode_point_set([(1.5, -2.0)]) == ONE_POINT_BYTES


@pytest.mark.parametrize("n", [0, 1, 7, 1000])
def test_encode_point_set_size(n):
    """Un PointSet de N points fait 4 + 8N octets."""
    assert len(encode_point_set(random_points(n))) == 4 + 8 * n


@pytest.mark.parametrize("seed", range(5))
def test_point_set_round_trip(seed):
    """`decode(encode(points)) == points` (points déjà en précision float 32)."""
    points = random_points(50, seed=seed)
    assert decode_point_set(encode_point_set(points)) == points


# --- Encodage / décodage de Triangles --------------------------------------


def test_encode_triangles_handcrafted():
    """L'encodage de Triangles produit exactement les octets attendus."""
    expected = (
        pack_point_set(SQUARE)
        + b"\x02\x00\x00\x00"
        + b"\x00\x00\x00\x00\x01\x00\x00\x00\x02\x00\x00\x00"
        + b"\x00\x00\x00\x00\x02\x00\x00\x00\x03\x00\x00\x00"
    )
    assert encode_triangles(SQUARE, [(0, 1, 2), (0, 2, 3)]) == expected


def test_encode_triangles_vertices_part_is_a_point_set():
    """La première partie de Triangles est strictement un PointSet."""
    data = encode_triangles(SQUARE, [(0, 1, 2)])
    assert data.startswith(encode_point_set(SQUARE))


@pytest.mark.parametrize(("n", "t"), [(0, 0), (2, 0), (3, 1), (4, 2), (100, 150)])
def test_encode_triangles_size(n, t):
    """Une structure Triangles fait 4 + 8N + 4 + 12T octets."""
    points = random_points(n)
    triangles = [(0, 1, 2)] * t
    assert len(encode_triangles(points, triangles)) == 4 + 8 * n + 4 + 12 * t


def test_encode_triangles_without_triangles():
    """Sans triangle, la seconde partie se réduit à T = 0."""
    data = encode_triangles([(0.0, 0.0), (1.0, 1.0)], [])
    assert data[-4:] == b"\x00\x00\x00\x00"
    assert unpack_triangles(data) == ([(0.0, 0.0), (1.0, 1.0)], [])


def test_encode_triangles_matches_reference_decoder():
    """Le résultat est relu correctement par un décodeur de référence."""
    triangles = [(0, 1, 2), (0, 2, 3)]
    points, decoded = unpack_triangles(encode_triangles(SQUARE, triangles))
    assert points == SQUARE
    assert decoded == triangles


def test_triangles_round_trip():
    """`decode_triangles(encode_triangles(...))` redonne les données d'origine."""
    points = random_points(30, seed=3)
    triangles = [(i, i + 1, i + 2) for i in range(28)]
    assert decode_triangles(encode_triangles(points, triangles)) == (points, triangles)


@pytest.mark.parametrize(
    "data",
    [
        pack_point_set(SQUARE),
        pack_point_set(SQUARE) + b"\x01\x00\x00\x00",
        pack_point_set(SQUARE) + struct.pack("<I3I", 1, 0, 1, 2) + b"\x00",
        pack_point_set(SQUARE) + struct.pack("<I3I", 1, 0, 1, 4),
    ],
    ids=[
        "sans-section-triangles",
        "triangle-manquant",
        "octets-en-trop",
        "indice-hors-limites",
    ],
)
def test_decode_triangles_rejects_malformed_data(data):
    """Des Triangles tronqués, trop longs ou incohérents sont refusés."""
    with pytest.raises(InvalidTrianglesError):
        decode_triangles(data)
