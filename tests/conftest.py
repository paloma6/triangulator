"""Fixtures communes à tous les tests."""

import pytest

from tests.helpers import round_points
from triangulator.app import create_app


class FakePointSetManagerClient:
    """Faux client du PointSetManager, configurable test par test.

    Renvoie `points` ou lève `error`, et enregistre les identifiants demandés
    dans `calls`.
    """

    def __init__(self) -> None:
        """Crée un faux client qui renvoie par défaut un carré de 4 points."""
        self.points = round_points([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
        self.error: Exception | None = None
        self.calls: list[str] = []

    def get_point_set(self, point_set_id: str) -> list[tuple[float, float]]:
        """Renvoie les points configurés (ou lève l'erreur configurée)."""
        self.calls.append(point_set_id)
        if self.error is not None:
            raise self.error
        return list(self.points)


@pytest.fixture
def fake_psm() -> FakePointSetManagerClient:
    """Faux client du PointSetManager."""
    return FakePointSetManagerClient()


@pytest.fixture
def client(fake_psm):
    """Client de test Flask branché sur le faux PointSetManager."""
    app = create_app(fake_psm)
    app.config["TESTING"] = True
    return app.test_client()
