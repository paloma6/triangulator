"""Outils partagés par les tests.

Ces fonctions sont volontairement indépendantes du code testé : on ne vérifie
pas l'implémentation avec elle-même.
"""

import math
import random
import statistics
import struct
import time
from collections.abc import Callable, Sequence
from fractions import Fraction

Point = tuple[float, float]

VALID_ID = "123e4567-e89b-12d3-a456-426614174000"
"""Un `PointSetID` valide utilisé dans les tests."""


# --- Format binaire -------------------------------------------------------


def f32(value: float) -> float:
    """Arrondit `value` à la précision d'un `float` 32 bits."""
    return struct.unpack("<f", struct.pack("<f", value))[0]


def round_points(points: Sequence[Point]) -> list[Point]:
    """Arrondit des points à la précision `float` 32 bits du format binaire."""
    return [(f32(x), f32(y)) for x, y in points]


def pack_point_set(points: Sequence[Point]) -> bytes:
    """Encode des points au format `PointSet` (référence pour les tests)."""
    flat = [coordinate for point in points for coordinate in point]
    return struct.pack(f"<I{len(flat)}f", len(points), *flat)


def unpack_triangles(data: bytes) -> tuple[list[Point], list[tuple[int, int, int]]]:
    """Décode le format `Triangles` (référence pour les tests)."""
    (count,) = struct.unpack_from("<I", data, 0)
    offset = 4
    points = []
    for _ in range(count):
        points.append(struct.unpack_from("<ff", data, offset))
        offset += 8
    (tri_count,) = struct.unpack_from("<I", data, offset)
    offset += 4
    triangles = []
    for _ in range(tri_count):
        triangles.append(struct.unpack_from("<III", data, offset))
        offset += 12
    assert offset == len(data), "octets en trop après les triangles"
    return points, triangles


# --- Jeux de points --------------------------------------------------------


def random_points(n: int, seed: int = 0, distribution: str = "uniform") -> list[Point]:
    """Génère `n` points reproductibles selon une distribution donnée.

    Distributions : `uniform`, `circle`, `grid`, `clustered`. Les points sont
    arrondis en `float` 32 bits, comme après un passage par le format binaire.
    """
    rng = random.Random(seed)
    if distribution == "uniform":
        pts = [(rng.uniform(-1000, 1000), rng.uniform(-1000, 1000)) for _ in range(n)]
    elif distribution == "circle":
        pts = []
        for _ in range(n):
            angle = rng.uniform(0, 2 * math.pi)
            pts.append((1000 * math.cos(angle), 1000 * math.sin(angle)))
    elif distribution == "grid":
        side = math.ceil(math.sqrt(n))
        pts = [(float(i % side), float(i // side)) for i in range(n)]
    elif distribution == "clustered":
        centers = [
            (rng.uniform(-1000, 1000), rng.uniform(-1000, 1000)) for _ in range(5)
        ]
        pts = []
        for i in range(n):
            cx, cy = centers[i % len(centers)]
            pts.append((rng.gauss(cx, 10), rng.gauss(cy, 10)))
    else:
        raise ValueError(f"distribution inconnue : {distribution}")
    return round_points(pts)


def regular_polygon(n: int, radius: float = 10.0) -> list[Point]:
    """Renvoie les `n` sommets d'un polygone régulier (points cocycliques)."""
    return [
        (radius * math.cos(2 * math.pi * k / n), radius * math.sin(2 * math.pi * k / n))
        for k in range(n)
    ]


def grid(
    width: int, height: int, step: float = 1.0, origin: Point = (0.0, 0.0)
) -> list[Point]:
    """Renvoie une grille régulière de `width` x `height` points."""
    ox, oy = origin
    return [(ox + i * step, oy + j * step) for j in range(height) for i in range(width)]


# --- Géométrie de référence -------------------------------------------------


def _cross(o: Point, a: Point, b: Point) -> float:
    """Produit vectoriel de `oa` et `ob`."""
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _cross_exact(o: Point, a: Point, b: Point) -> Fraction:
    """Produit vectoriel de `oa` et `ob`, calculé sans erreur d'arrondi."""
    ox, oy, ax, ay, bx, by = (Fraction(v) for v in (*o, *a, *b))
    return (ax - ox) * (by - oy) - (ay - oy) * (bx - ox)


def _sign(value: float, eps: float) -> int:
    """Signe de `value` avec une tolérance `eps`."""
    if value > eps:
        return 1
    if value < -eps:
        return -1
    return 0


def _hull(points: set[Point]) -> list[Point]:
    """Enveloppe convexe stricte (algorithme de la chaîne monotone)."""
    pts = sorted(points)
    if len(pts) < 3:
        return pts
    lower: list[Point] = []
    for p in pts:
        while len(lower) >= 2 and _cross_exact(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper: list[Point] = []
    for p in reversed(pts):
        while len(upper) >= 2 and _cross_exact(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _polygon_area(polygon: list[Point]) -> float:
    """Aire d'un polygone simple (formule du lacet)."""
    total = 0.0
    for i, (x1, y1) in enumerate(polygon):
        x2, y2 = polygon[(i + 1) % len(polygon)]
        total += x1 * y2 - x2 * y1
    return abs(total) / 2


def _on_segment(p: Point, a: Point, b: Point) -> bool:
    """Indique si `p` est sur le segment `[a, b]` (calcul exact)."""
    if _cross_exact(a, b, p) != 0:
        return False
    return min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[
        1
    ] <= max(a[1], b[1])


def _segments_cross(p1: Point, p2: Point, q1: Point, q2: Point, eps: float) -> bool:
    """Indique si deux segments se croisent ailleurs qu'en une extrémité commune."""
    if {p1, p2} & {q1, q2}:
        return False
    s1 = _sign(_cross(p1, p2, q1), eps)
    s2 = _sign(_cross(p1, p2, q2), eps)
    s3 = _sign(_cross(q1, q2, p1), eps)
    s4 = _sign(_cross(q1, q2, p2), eps)
    return s1 * s2 < 0 and s3 * s4 < 0


def _strictly_inside_triangle(
    p: Point, a: Point, b: Point, c: Point, eps: float
) -> bool:
    """Indique si `p` est strictement à l'intérieur du triangle `abc`."""
    signs = {
        _sign(_cross(a, b, p), eps),
        _sign(_cross(b, c, p), eps),
        _sign(_cross(c, a, p), eps),
    }
    return signs in ({1}, {-1})


def _circumcircle(a: Point, b: Point, c: Point) -> tuple[Point, float]:
    """Centre et rayon du cercle circonscrit à `abc`."""
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    ux = (
        (a[0] ** 2 + a[1] ** 2) * (b[1] - c[1])
        + (b[0] ** 2 + b[1] ** 2) * (c[1] - a[1])
        + (c[0] ** 2 + c[1] ** 2) * (a[1] - b[1])
    ) / d
    uy = (
        (a[0] ** 2 + a[1] ** 2) * (c[0] - b[0])
        + (b[0] ** 2 + b[1] ** 2) * (a[0] - c[0])
        + (c[0] ** 2 + c[1] ** 2) * (b[0] - a[0])
    ) / d
    return (ux, uy), math.dist((ux, uy), a)


def assert_valid_triangulation(
    points: Sequence[Point],
    triangles: Sequence[Sequence[int]],
    check_delaunay: bool = True,
) -> None:
    """Vérifie qu'un résultat est une triangulation valide de `points`.

    Propriétés vérifiées (voir PLAN.md, section 4) : indices valides,
    triangles non dégénérés, tous les points utilisés, nombre de triangles
    égal à `2n - h - 2`, aire totale égale à celle de l'enveloppe convexe,
    aucune arête qui se croise, aucun point à l'intérieur d'un triangle et,
    si `check_delaunay`, critère du cercle vide.
    """
    pts = list(points)
    distinct = set(pts)
    xs = [p[0] for p in pts] or [0.0]
    ys = [p[1] for p in pts] or [0.0]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-12)
    eps = 1e-9 * span * span

    # 1. Indices valides.
    for tri in triangles:
        assert len(tri) == 3, f"triangle à {len(tri)} sommets : {tri}"
        for i in tri:
            assert isinstance(i, int) and not isinstance(i, bool), (
                f"indice non entier : {i!r}"
            )
            assert 0 <= i < len(pts), f"indice hors limites : {i}"
        assert len(set(tri)) == 3, f"sommet répété dans {tri}"

    coords = [tuple(pts[i] for i in tri) for tri in triangles]

    # 2. Triangles non dégénérés. Calcul exact : un triangle très fin mais
    # valide ne doit pas être pris pour un triangle plat.
    for tri, (a, b, c) in zip(triangles, coords, strict=True):
        assert _cross_exact(a, b, c) != 0, f"triangle plat : {tri}"

    hull = _hull(distinct)
    if len(hull) < 3:
        assert list(triangles) == [], (
            "aucun triangle attendu (moins de 3 points ou alignés)"
        )
        return

    # 3. Tous les points (distincts) sont utilisés.
    used = {p for tri in coords for p in tri}
    assert used == distinct, f"{len(distinct - used)} point(s) non utilisé(s)"

    # 4. Nombre de triangles : 2n - h - 2.
    h = sum(
        1
        for p in distinct
        if any(
            _on_segment(p, hull[i], hull[(i + 1) % len(hull)]) for i in range(len(hull))
        )
    )
    expected = 2 * len(distinct) - h - 2
    assert len(triangles) == expected, (
        f"{len(triangles)} triangles au lieu de {expected}"
    )

    # 5. Couverture de l'enveloppe convexe.
    total = sum(abs(_cross(a, b, c)) / 2 for a, b, c in coords)
    assert math.isclose(total, _polygon_area(hull), rel_tol=1e-6), (
        "aire totale incorrecte"
    )

    # 6. Pas de chevauchement : aucune arête croisée, aucun point dans un triangle.
    edges = sorted(
        {tuple(sorted((t[i], t[(i + 1) % 3]))) for t in coords for i in range(3)}
    )
    for i, (p1, p2) in enumerate(edges):
        for q1, q2 in edges[i + 1 :]:
            assert not _segments_cross(p1, p2, q1, q2, eps), (
                f"arêtes croisées : {p1}-{p2} / {q1}-{q2}"
            )
    for a, b, c in coords:
        for p in distinct - {a, b, c}:
            assert not _strictly_inside_triangle(p, a, b, c, eps), (
                f"{p} dans le triangle {a, b, c}"
            )

    # 7. Critère de Delaunay (cercle circonscrit vide).
    if check_delaunay:
        for a, b, c in coords:
            center, radius = _circumcircle(a, b, c)
            for p in distinct - {a, b, c}:
                assert math.dist(center, p) >= radius * (1 - 1e-7), (
                    f"{p} dans le cercle circonscrit de {a, b, c}"
                )


# --- Mesure de performance -------------------------------------------------


def measure(func: Callable[[], object], repeat: int = 5) -> float:
    """Exécute `func` `repeat` fois et renvoie la durée médiane en secondes."""
    durations = []
    for _ in range(repeat):
        start = time.perf_counter()
        func()
        durations.append(time.perf_counter() - start)
    return statistics.median(durations)
