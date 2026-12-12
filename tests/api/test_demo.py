"""Tests de la démo graphique (bonus) : page HTML et route JSON."""

import pytest

from tests.helpers import assert_valid_triangulation, random_points
from triangulator import triangulation
from triangulator.demo import MAX_DEMO_POINTS

URL = "/demo/triangulation"


def test_demo_page_is_served(client):
    """`GET /` renvoie la page HTML de la démo, avec sa zone de dessin."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert b"<canvas" in response.data
    assert URL.encode() in response.data


def test_demo_triangulation(client):
    """Des points valides donnent une triangulation valide en JSON."""
    points = random_points(50, seed=5)
    response = client.post(URL, json={"points": [list(p) for p in points]})
    assert response.status_code == 200
    assert response.mimetype == "application/json"
    triangles = response.get_json()["triangles"]
    assert_valid_triangulation(points, [tuple(t) for t in triangles])


def test_demo_accepts_integer_coordinates(client):
    """Les coordonnées entières (clics à la souris) sont acceptées."""
    response = client.post(URL, json={"points": [[0, 0], [10, 0], [0, 10]]})
    assert response.status_code == 200
    assert len(response.get_json()["triangles"]) == 1


@pytest.mark.parametrize(
    "points",
    [[], [[1, 1]], [[0, 0], [1, 1], [2, 2]]],
    ids=["vide", "un-point", "alignes"],
)
def test_demo_without_triangle(client, points):
    """Sans triangle possible, la réponse est une liste vide (pas une erreur)."""
    response = client.post(URL, json={"points": points})
    assert response.status_code == 200
    assert response.get_json() == {"triangles": []}


def test_demo_uses_the_triangulation_module(client, monkeypatch):
    """La démo appelle bien l'algorithme du module `triangulation`."""
    monkeypatch.setattr(triangulation, "triangulate", lambda points: [(0, 1, 2)])
    response = client.post(URL, json={"points": [[0, 0], [1, 0], [0, 1]]})
    assert response.get_json() == {"triangles": [[0, 1, 2]]}


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"points": "abc"},
        {"points": [[1, 2, 3]]},
        {"points": [[1]]},
        {"points": [["a", 1]]},
        {"points": [[True, 1]]},
        {"points": [[None, 1]]},
        {"points": [{"x": 1, "y": 2}]},
        [[0, 0], [1, 0], [0, 1]],
        {"points": [[0, 0]] * (MAX_DEMO_POINTS + 1)},
    ],
    ids=[
        "sans-points",
        "pas-une-liste",
        "trois-coordonnees",
        "une-coordonnee",
        "texte",
        "booleen",
        "null",
        "objet",
        "liste-seule",
        "trop-de-points",
    ],
)
def test_demo_rejects_invalid_json(client, body):
    """Un corps JSON mal formé donne 400 avec une erreur JSON."""
    response = client.post(URL, json=body)
    assert response.status_code == 400
    assert response.get_json()["code"] == "INVALID_INPUT"


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_demo_rejects_non_finite_coordinates(client, value):
    """NaN et l'infini (acceptés par le JSON de Python) sont refusés."""
    body = f'{{"points": [[0, 0], [1, 0], [{value}, 1]]}}'
    response = client.post(URL, data=body, content_type="application/json")
    assert response.status_code == 400


def test_demo_rejects_non_json_body(client):
    """Un corps qui n'est pas du JSON donne 400."""
    response = client.post(
        URL, data=b"\x00\x01", content_type="application/octet-stream"
    )
    assert response.status_code == 400


def test_demo_route_only_accepts_post(client):
    """La route de calcul n'accepte que POST."""
    assert client.get(URL).status_code == 405
