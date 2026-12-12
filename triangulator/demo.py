"""Démo graphique (bonus, hors sujet du TP).

Ajoute deux routes à l'application :

- `GET /` : une page HTML où l'on place des points à la souris et où l'on
  voit leur triangulation ;
- `POST /demo/triangulation` : reçoit des points en JSON
  (`{"points": [[x, y], ...]}`) et renvoie les triangles en JSON
  (`{"triangles": [[i, j, k], ...]}`).

Contrairement à l'API principale, cette route ne passe pas par le
PointSetManager : elle sert uniquement à visualiser l'algorithme.
"""

import math

from flask import Flask, Response, current_app, jsonify, request

from triangulator import triangulation
from triangulator.binary import Point

MAX_DEMO_POINTS = 5000
"""Nombre maximal de points acceptés par la démo."""


class _InvalidDemoInput(ValueError):
    """Le corps JSON envoyé à la démo est invalide."""


def _is_number(value: object) -> bool:
    """Indique si `value` est un nombre fini (les booléens sont refusés)."""
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _parse_points(body: object) -> list[Point]:
    """Extrait et valide la liste de points du corps JSON."""
    if not isinstance(body, dict) or not isinstance(body.get("points"), list):
        raise _InvalidDemoInput('le corps doit être {"points": [[x, y], ...]}')
    raw_points = body["points"]
    if len(raw_points) > MAX_DEMO_POINTS:
        raise _InvalidDemoInput(f"au plus {MAX_DEMO_POINTS} points")
    points = []
    for raw in raw_points:
        if not (isinstance(raw, list) and len(raw) == 2 and all(map(_is_number, raw))):
            raise _InvalidDemoInput(f"point invalide : {raw!r}")
        points.append((float(raw[0]), float(raw[1])))
    return points


def register_demo(app: Flask) -> None:
    """Ajoute les routes de la démo graphique à `app`."""

    @app.get("/")
    def demo_page() -> Response:
        """Renvoie la page HTML de la démo."""
        return current_app.send_static_file("demo.html")

    @app.post("/demo/triangulation")
    def demo_triangulation() -> Response | tuple[Response, int]:
        """Triangule les points reçus en JSON et renvoie les triangles en JSON."""
        try:
            points = _parse_points(request.get_json(silent=True))
        except _InvalidDemoInput as error:
            return jsonify(code="INVALID_INPUT", message=str(error)), 400
        triangles = triangulation.triangulate(points)
        return jsonify(triangles=[list(triangle) for triangle in triangles])
