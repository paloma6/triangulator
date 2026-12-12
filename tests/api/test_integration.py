"""Test d'intégration : vrai client HTTP contre un faux PointSetManager local.

Contrairement aux tests de l'API, le réseau n'est pas simulé : un petit
serveur Flask qui imite le PointSetManager tourne sur un port local.
"""

import socket
import threading

import pytest
from flask import Flask, Response, jsonify
from werkzeug.serving import make_server

from tests.helpers import (
    VALID_ID,
    assert_valid_triangulation,
    pack_point_set,
    unpack_triangles,
)
from triangulator.app import create_app
from triangulator.psm_client import PointSetManagerClient

UNKNOWN_ID = "00000000-0000-0000-0000-000000000000"
POINTS = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0), (2.0, 1.0)]


def make_fake_point_set_manager(store: dict[str, bytes]) -> Flask:
    """Crée un faux PointSetManager qui sert les `PointSet` de `store`."""
    fake = Flask("fake_point_set_manager")

    @fake.get("/pointset/<point_set_id>")
    def get_point_set(point_set_id):
        """Renvoie le PointSet demandé ou 404."""
        if point_set_id not in store:
            return jsonify(code="NOT_FOUND", message="PointSet inconnu"), 404
        return Response(store[point_set_id], mimetype="application/octet-stream")

    return fake


@pytest.fixture
def point_set_manager_url():
    """Démarre le faux PointSetManager dans un thread et renvoie son URL."""
    store = {VALID_ID: pack_point_set(POINTS)}
    server = make_server("127.0.0.1", 0, make_fake_point_set_manager(store))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    thread.join()


def closed_port_url() -> str:
    """Renvoie l'URL d'un port local sur lequel rien n'écoute."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}"


def triangulator_client(base_url: str):
    """Client de test du Triangulator, branché sur un vrai client HTTP."""
    return create_app(PointSetManagerClient(base_url, timeout=2.0)).test_client()


def test_end_to_end_triangulation(point_set_manager_url):
    """Le Triangulator récupère le PointSet par HTTP et renvoie la triangulation."""
    response = triangulator_client(point_set_manager_url).get(
        f"/triangulation/{VALID_ID}"
    )
    assert response.status_code == 200
    points, triangles = unpack_triangles(response.data)
    assert points == POINTS
    assert_valid_triangulation(points, triangles)


def test_end_to_end_unknown_point_set(point_set_manager_url):
    """Un 404 du PointSetManager est renvoyé en 404 au client."""
    response = triangulator_client(point_set_manager_url).get(
        f"/triangulation/{UNKNOWN_ID}"
    )
    assert response.status_code == 404


def test_end_to_end_point_set_manager_down():
    """Si le PointSetManager ne répond pas, le Triangulator renvoie 503."""
    response = triangulator_client(closed_port_url()).get(f"/triangulation/{VALID_ID}")
    assert response.status_code == 503
