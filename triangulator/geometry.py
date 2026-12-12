"""Fonctions de géométrie utilisées par l'algorithme de triangulation."""

from triangulator.binary import Point


def orientation(a: Point, b: Point, c: Point) -> float:
    """Donne l'orientation du triplet `(a, b, c)`.
    """
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def triangle_area(a: Point, b: Point, c: Point) -> float:
    """Donne l'aire (toujours positive ou nulle) du triangle `abc`."""
    return abs(orientation(a, b, c)) / 2


def in_circumcircle(a: Point, b: Point, c: Point, d: Point) -> bool:
    """Indique si `d` est strictement à l'intérieur du cercle circonscrit à `abc`.
    """
    if orientation(a, b, c) < 0:
        b, c = c, b
    ax, ay = a[0] - d[0], a[1] - d[1]
    bx, by = b[0] - d[0], b[1] - d[1]
    cx, cy = c[0] - d[0], c[1] - d[1]
    determinant = (
        (ax * ax + ay * ay) * (bx * cy - cx * by)
        - (bx * bx + by * by) * (ax * cy - cx * ay)
        + (cx * cx + cy * cy) * (ax * by - bx * ay)
    )
    return determinant > 0


def convex_hull(points: list[Point]) -> list[Point]:
    """Donne l'enveloppe convexe de `points` dans le sens trigonométrique.
    """
    ordered = sorted(set(points))
    if len(ordered) < 3:
        return ordered

    def half_hull(sequence: list[Point]) -> list[Point]:
        """Construit une moitié (basse ou haute) de l'enveloppe."""
        chain: list[Point] = []
        for point in sequence:
            while len(chain) >= 2 and orientation(chain[-2], chain[-1], point) <= 0:
                chain.pop()
            chain.append(point)
        return chain

    lower = half_hull(ordered)
    upper = half_hull(ordered[::-1])
    return lower[:-1] + upper[:-1]
