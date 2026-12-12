"""Tests de l'API HTTP du Triangulator (PLAN.md, section 6).

Le PointSetManager est remplacé par un faux client (fixture `fake_psm`).
"""

import pytest

from tests.helpers import (
    VALID_ID,
    assert_valid_triangulation,
    random_points,
    unpack_triangles,
)
from triangulator import app as app_module
from triangulator import triangulation
from triangulator.psm_client import (
    InvalidPointSetDataError,
    PointSetManagerBadRequestError,
    PointSetManagerUnavailableError,
    PointSetNotFoundError,
)

URL = f"/triangulation/{VALID_ID}"


def assert_json_error(response, status):
    """Vérifie le statut et le format JSON `{code, message}` d'une erreur."""
    assert response.status_code == status
    assert response.mimetype == "application/json"
    body = response.get_json()
    assert isinstance(body.get("code"), str) and body["code"]
    assert isinstance(body.get("message"), str) and body["message"]


# --- Cas nominal -----------------------------------------------------------


def test_triangulation_ok(client, fake_psm):
    """Une requête valide renvoie 200 et des Triangles binaires."""
    response = client.get(URL)
    assert response.status_code == 200
    assert response.mimetype == "application/octet-stream"
    points, triangles = unpack_triangles(response.data)
    assert points == fake_psm.points
    assert len(triangles) == 2
    assert_valid_triangulation(points, triangles)


def test_point_set_id_is_forwarded(client, fake_psm):
    """L'identifiant demandé est transmis tel quel au PointSetManager."""
    client.get(URL)
    assert fake_psm.calls == [VALID_ID]


def test_uppercase_uuid_is_accepted(client, fake_psm):
    """Un UUID en majuscules reste un UUID valide."""
    assert (
        client.get(
            URL.upper().replace("/TRIANGULATION/", "/triangulation/")
        ).status_code
        == 200
    )


def test_larger_point_set(client, fake_psm):
    """Un ensemble de taille moyenne est triangulé de bout en bout."""
    fake_psm.points = random_points(100, seed=4)
    response = client.get(URL)
    assert response.status_code == 200
    points, triangles = unpack_triangles(response.data)
    assert points == fake_psm.points
    assert_valid_triangulation(points, triangles)


@pytest.mark.parametrize(
    "points",
    [[], [(0.0, 0.0)], [(0.0, 0.0), (1.0, 1.0), (2.0, 2.0)]],
    ids=["vide", "un-point", "alignes"],
)
def test_point_set_without_triangle(client, fake_psm, points):
    """Un ensemble sans triangle possible renvoie 200 avec T = 0."""
    fake_psm.points = points
    response = client.get(URL)
    assert response.status_code == 200
    assert unpack_triangles(response.data) == (points, [])


# --- Cas d'erreur ----------------------------------------------------------


@pytest.mark.parametrize(
    "point_set_id",
    [
        "abc",
        "123",
        "123e4567-e89b-12d3-a456",
        "123e4567-e89b-12d3-a456-4266141740001",
        "123e4567e89b12d3a456426614174000xx",
        "zzzzzzzz-zzzz-zzzz-zzzz-zzzzzzzzzzzz",
    ],
    ids=[
        "texte",
        "nombre",
        "tronque",
        "trop-long",
        "sans-tirets-invalide",
        "caracteres-invalides",
    ],
)
def test_invalid_uuid_returns_400(client, fake_psm, point_set_id):
    """Un identifiant non UUID donne 400 sans appeler le PointSetManager."""
    assert_json_error(client.get(f"/triangulation/{point_set_id}"), 400)
    assert fake_psm.calls == []


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (PointSetNotFoundError("inconnu"), 404),
        (PointSetManagerUnavailableError("injoignable"), 503),
        (InvalidPointSetDataError("binaire corrompu"), 500),
        (PointSetManagerBadRequestError("refusé"), 500),
    ],
    ids=["psm-404", "psm-injoignable", "psm-binaire-corrompu", "psm-400"],
)
def test_point_set_manager_errors(client, fake_psm, error, status):
    """Chaque erreur du PointSetManager donne le bon code HTTP."""
    fake_psm.error = error
    assert_json_error(client.get(URL), status)


def test_triangulation_failure_returns_500(client, monkeypatch):
    """Une exception inattendue de l'algorithme donne 500, pas un crash."""

    def boom(points):
        """Lève une erreur pour simuler un échec de l'algorithme."""
        raise RuntimeError("échec simulé")

    monkeypatch.setattr(triangulation, "triangulate", boom)
    monkeypatch.setattr(app_module, "triangulate", boom, raising=False)
    assert_json_error(client.get(URL), 500)


@pytest.mark.parametrize("method", ["post", "put", "delete", "patch"])
def test_unsupported_methods_return_405(client, method):
    """Seule la méthode GET est acceptée."""
    assert getattr(client, method)(URL).status_code == 405


@pytest.mark.parametrize(
    "path", ["/triangulation", "/triangulation/", "/pointset/" + VALID_ID]
)
def test_unknown_routes_return_404(client, path):
    """Les routes non définies par la spec renvoient 404.

    `/` n'est plus dans la liste : la démo graphique (bonus) y est servie.
    """
    assert client.get(path).status_code == 404
