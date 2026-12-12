"""Tests de performance du codec binaire (PLAN.md, section 7)."""

import pytest

from tests.helpers import measure, pack_point_set, random_points
from triangulator.binary import decode_point_set, encode_point_set, encode_triangles

pytestmark = pytest.mark.perf

SIZES = [10, 1_000, 100_000, 1_000_000]

# Codec linéaire : x10 points => environ x10 de temps, un codec quadratique
# donnerait environ x100. Le seuil était à x20 dans le plan initial, mais à
# 1 000 000 de points l'allocation mémoire et le ramasse-miettes de Python
# donnent en pratique x16 à x23 pour un codec linéaire : x30 laisse de la marge
# tout en détectant toujours un comportement quadratique.
MAX_LINEAR_RATIO = 30


@pytest.mark.parametrize("n", SIZES)
def test_perf_decode_point_set(n):
    """Mesure le temps de décodage d'un PointSet de n points."""
    data = pack_point_set(random_points(n))
    duration = measure(lambda: decode_point_set(data), repeat=3)
    print(f"\n[perf] decode_point_set n={n}: {duration * 1000:.2f} ms")


@pytest.mark.parametrize("n", SIZES)
def test_perf_encode_point_set(n):
    """Mesure le temps d'encodage d'un PointSet de n points."""
    points = random_points(n)
    duration = measure(lambda: encode_point_set(points), repeat=3)
    print(f"\n[perf] encode_point_set n={n}: {duration * 1000:.2f} ms")


@pytest.mark.parametrize("n", SIZES[:-1])
def test_perf_encode_triangles(n):
    """Mesure l'encodage de Triangles (environ 2n triangles pour n points)."""
    points = random_points(n)
    triangles = [(i % n, (i + 1) % n, (i + 2) % n) for i in range(2 * n)]
    duration = measure(lambda: encode_triangles(points, triangles), repeat=3)
    print(f"\n[perf] encode_triangles n={n}: {duration * 1000:.2f} ms")


def test_decode_scales_linearly():
    """Le décodage passe de 100 000 à 1 000 000 de points en temps linéaire."""
    small = pack_point_set(random_points(100_000))
    large = pack_point_set(random_points(1_000_000))
    ratio = measure(lambda: decode_point_set(large), 3) / measure(
        lambda: decode_point_set(small), 3
    )
    print(f"\n[perf] decode ratio x10 points: x{ratio:.1f}")
    assert ratio < MAX_LINEAR_RATIO
