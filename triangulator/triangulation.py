"""Algorithme de triangulation (Delaunay) d'un ensemble de points 2D. """

import math

from triangulator.binary import Point, Triangle
from triangulator.geometry import convex_hull, in_circumcircle, orientation

GHOST = -1
"""Indice du sommet fantôme, situé à l'infini."""

Edge = tuple[int, int]


class _Mesh:
    """Triangulation en cours de construction.
    """

    def __init__(self, points: list[Point], first: tuple[int, int, int]) -> None:
        """Crée une triangulation réduite au triangle `first` (non plat)."""
        self.points = points
        a, b, c = first
        if orientation(points[a], points[b], points[c]) < 0:
            b, c = c, b
        self.triangles: dict[int, Triangle] = {}
        self.edges: dict[Edge, int] = {}
        self._next_id = 0
        self._last = self._add(a, b, c)
        self._add(b, a, GHOST)
        self._add(c, b, GHOST)
        self._add(a, c, GHOST)

    def _add(self, a: int, b: int, c: int) -> int:
        """Ajoute le triangle `abc` (sens trigonométrique) et renvoie son id."""
        triangle_id = self._next_id
        self._next_id += 1
        self.triangles[triangle_id] = (a, b, c)
        self.edges[a, b] = triangle_id
        self.edges[b, c] = triangle_id
        self.edges[c, a] = triangle_id
        return triangle_id

    def _remove(self, triangle_id: int) -> None:
        """Supprime un triangle et ses arêtes."""
        a, b, c = self.triangles.pop(triangle_id)
        for edge in ((a, b), (b, c), (c, a)):
            if self.edges.get(edge) == triangle_id:
                del self.edges[edge]

    def _in_circle(self, triangle: Triangle, point: Point) -> bool:
        """Indique si point est strictement dans le cercle circonscrit.
        """
        a, b, c = triangle
        if GHOST not in triangle:
            return in_circumcircle(
                self.points[a], self.points[b], self.points[c], point
            )
        u, v = (a, b) if c == GHOST else (b, c) if a == GHOST else (c, a)
        p, q = self.points[u], self.points[v]
        side = orientation(p, q, point)
        if side != 0:
            return side > 0
        # Point aligné avec l'arête : dedans seulement s'il est entre p et q.
        return (point[0] - p[0]) * (q[0] - p[0]) + (point[1] - p[1]) * (
            q[1] - p[1]
        ) > 0 and (point[0] - q[0]) * (p[0] - q[0]) + (point[1] - q[1]) * (
            p[1] - q[1]
        ) > 0

    def _locate(self, point: Point, max_steps: int | None = None) -> int:
        """Renvoie un triangle dont le cercle circonscrit contient `point`.
        """
        current = self._last
        steps = len(self.triangles) if max_steps is None else max_steps
        for _ in range(steps):
            a, b, c = self.triangles[current]
            for u, v in ((a, b), (b, c), (c, a)):
                if orientation(self.points[u], self.points[v], point) < 0:
                    current = self.edges[v, u]
                    if GHOST in self.triangles[current]:
                        return current
                    break
            else:
                return current
        return self._locate_exhaustive(point)

    def _locate_exhaustive(self, point: Point) -> int:
        """Cherche, parmi tous les triangles, un triangle qui convient (il en existe tjr un).
        """
        return next(
            triangle_id
            for triangle_id, triangle in self.triangles.items()
            if self._in_circle(triangle, point)
        )

    def insert(self, vertex: int) -> None:
        """Insère le point d'indice `vertex` (algorithme de Bowyer-Watson)."""
        point = self.points[vertex]
        start = self._locate(point)

        cavity = {start}
        visited = {start}
        stack = [start]
        while stack:
            for u, v in _edges(self.triangles[stack.pop()]):
                neighbour = self.edges.get((v, u))
                if neighbour is None or neighbour in visited:
                    continue
                visited.add(neighbour)
                if self._in_circle(self.triangles[neighbour], point):
                    cavity.add(neighbour)
                    stack.append(neighbour)

        border = [
            (u, v)
            for triangle_id in cavity
            for u, v in _edges(self.triangles[triangle_id])
            if self.edges.get((v, u)) not in cavity
        ]
        for triangle_id in cavity:
            self._remove(triangle_id)
        for u, v in border:
            triangle_id = self._add(u, v, vertex)
            if GHOST not in (u, v):
                self._last = triangle_id

    def real_triangles(self) -> list[Triangle]:
        """Renvoie les triangles qui ne sont pas fantômes."""
        return [t for t in self.triangles.values() if GHOST not in t]


def _edges(triangle: Triangle) -> tuple[Edge, Edge, Edge]:
    """Renvoie les trois arêtes orientées d'un triangle."""
    a, b, c = triangle
    return (a, b), (b, c), (c, a)


def _insertion_order(points: list[Point]) -> list[int]:
    """Ordonne les points pour que deux points consécutifs soient proches.
    """
    ys = [y for _, y in points]
    bottom, height = min(ys), (max(ys) - min(ys)) or 1.0
    strips = max(1, math.isqrt(len(points) // 2))

    def key(index: int) -> tuple[int, float]:
        """Clé de tri : numéro de bande, puis x dans un sens ou dans l'autre."""
        x, y = points[index]
        strip = min(int((y - bottom) / height * strips), strips - 1)
        return strip, x if strip % 2 == 0 else -x

    return sorted(range(len(points)), key=key)


def triangulate(points: list[Point]) -> list[Triangle]:
    """Triangule un ensemble de points et renvoie la liste des triangles.
    """
    # Un seul indice par position : celui de la première occurrence.
    first_index: dict[Point, int] = {}
    for index, (x, y) in enumerate(points):
        first_index.setdefault((x, y), index)
    unique = list(first_index)

    # Moins de 3 points distincts ou tous alignés : aucun triangle possible.
    if len(convex_hull(unique)) < 3:
        return []

    order = _insertion_order(unique)
    # Premier triangle : les deux premiers points et le premier point qui
    # n'est pas aligné avec eux (il existe, puisque l'enveloppe n'est pas plate).
    a, b = order[0], order[1]
    c = next(i for i in order[2:] if orientation(unique[a], unique[b], unique[i]) != 0)
    mesh = _Mesh(unique, (a, b, c))
    for vertex in order:
        if vertex not in (a, b, c):
            mesh.insert(vertex)
    return [
        tuple(first_index[unique[vertex]] for vertex in triangle)
        for triangle in mesh.real_triangles()
    ]
