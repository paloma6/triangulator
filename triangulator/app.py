"""API HTTP du Triangulator (voir `api/triangulator.yml`).

Route exposée : `GET /triangulation/<pointSetId>`.

Codes de retour :

- 200 : `Triangles` binaire (`application/octet-stream`) ;
- 400 : `pointSetId` qui n'est pas un UUID ;
- 404 : `PointSet` inconnu du PointSetManager ;
- 500 : données invalides reçues ou échec de la triangulation ;
- 503 : PointSetManager injoignable.

Les erreurs sont renvoyées en JSON : `{"code": ..., "message": ...}`.
"""

import re

from flask import Flask, Response, jsonify
from werkzeug.exceptions import HTTPException

from triangulator import triangulation
from triangulator.binary import encode_triangles
from triangulator.demo import register_demo
from triangulator.psm_client import (
    PointSetManagerClient,
    PointSetManagerError,
    PointSetManagerUnavailableError,
    PointSetNotFoundError,
)

_UUID = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
"""Format canonique d'un UUID (8-4-4-4-12 chiffres hexadécimaux)."""


def _error(code: str, message: str, status: int) -> tuple[Response, int]:
    """Construit une réponse d'erreur JSON `{"code", "message"}`."""
    return jsonify(code=code, message=message), status


def create_app(psm_client: PointSetManagerClient | None = None) -> Flask:
    """Crée l'application Flask du Triangulator.

    `psm_client` permet d'injecter le client du PointSetManager (utile pour
    les tests) ; par défaut il est créé avec
    `PointSetManagerClient.from_env()`.
    """
    app = Flask(__name__)
    point_set_manager = psm_client or PointSetManagerClient.from_env()

    @app.errorhandler(HTTPException)
    def http_error(error: HTTPException) -> tuple[Response, int]:
        """Renvoie les erreurs HTTP de Flask (404, 405...) au format JSON."""
        name = (error.name or "error").upper().replace(" ", "_")
        return _error(name, error.description or "", error.code or 500)

    @app.get("/triangulation/<point_set_id>")
    def get_triangulation(point_set_id: str) -> Response | tuple[Response, int]:
        """Récupère le PointSet, le triangule et renvoie les Triangles binaires."""
        if not _UUID.fullmatch(point_set_id):
            return _error("INVALID_ID", f"{point_set_id!r} n'est pas un UUID", 400)
        try:
            points = point_set_manager.get_point_set(point_set_id)
        except PointSetNotFoundError as error:
            return _error("NOT_FOUND", str(error), 404)
        except PointSetManagerUnavailableError as error:
            return _error("POINT_SET_MANAGER_UNAVAILABLE", str(error), 503)
        except PointSetManagerError as error:
            app.logger.error("réponse invalide du PointSetManager : %s", error)
            return _error("INVALID_POINT_SET", str(error), 500)
        try:
            # Appel via le module, pour pouvoir le remplacer dans les tests.
            triangles = triangulation.triangulate(points)
        except Exception:
            app.logger.exception("échec de la triangulation de %s", point_set_id)
            return _error(
                "TRIANGULATION_FAILED", "la triangulation n'a pas pu être calculée", 500
            )
        return Response(
            encode_triangles(points, triangles), mimetype="application/octet-stream"
        )

    register_demo(app)
    return app
