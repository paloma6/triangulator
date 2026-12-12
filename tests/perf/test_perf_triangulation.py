"""Tests de performance de la triangulation et de l'API (PLAN.md, section 7)."""

import pytest

from tests.helpers import VALID_ID, measure, random_points
from triangulator.app import create_app
from triangulator.triangulation import triangulate

pytestmark = pytest.mark.perf

DISTRIBUTIONS = ["uniform", "circle", "grid", "clustered"]

# Attendu en O(n log n) : x10 points => environ x13 de temps. Au-delà de x30,
# la complexité est probablement quadratique. Seuil à ajuster (et à justifier
# dans le RETEX) selon l'algorithme retenu.
MAX_RATIO_X10 = 30


@pytest.mark.parametrize("distribution", DISTRIBUTIONS)
@pytest.mark.parametrize("n", [10, 100, 1_000, 10_000])
def test_perf_triangulation(n, distribution):
    """Mesure la triangulation de n points selon plusieurs distributions."""
    points = random_points(n, seed=0, distribution=distribution)
    duration = measure(lambda: triangulate(points), repeat=5 if n <= 1_000 else 1)
    print(f"\n[perf] triangulate n={n} {distribution}: {duration * 1000:.2f} ms")


def test_triangulation_complexity():
    """Dix fois plus de points ne prend pas plus de 30 fois plus de temps."""
    small = random_points(200, seed=1)
    large = random_points(2_000, seed=1)
    ratio = measure(lambda: triangulate(large), 3) / measure(
        lambda: triangulate(small), 3
    )
    print(f"\n[perf] triangulate ratio x10 points: x{ratio:.1f}")
    assert ratio < MAX_RATIO_X10


def test_perf_api_end_to_end(fake_psm):
    """Mesure le temps de réponse complet de l'API pour 1 000 points."""
    fake_psm.points = random_points(1_000, seed=2)
    client = create_app(fake_psm).test_client()

    def request():
        """Envoie une requête et vérifie qu'elle réussit."""
        assert client.get(f"/triangulation/{VALID_ID}").status_code == 200

    duration = measure(request, repeat=3)
    print(f"\n[perf] API 1 000 points: {duration * 1000:.2f} ms")
