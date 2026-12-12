"""Encodage et décodage des représentations binaires `PointSet` et `Triangles`.

Toutes les valeurs sont en little-endian :

- `PointSet` : un `unsigned long` (4 octets) N, puis N points de 8 octets
  (X puis Y, deux `float` 32 bits).
- `Triangles` : un `PointSet` (les sommets), puis un `unsigned long` T, puis
  T triangles de 12 octets (trois `unsigned long`, indices des sommets).
"""

import math
import struct

Point = tuple[float, float]
"""Un point 2D `(x, y)`."""

Triangle = tuple[int, int, int]
"""Un triangle, donné par les indices de ses trois sommets."""


class InvalidPointSetError(ValueError):
    """Les octets reçus ne forment pas un `PointSet` valide."""


class InvalidTrianglesError(ValueError):
    """Les octets reçus ne forment pas une structure `Triangles` valide."""


_COUNT = struct.Struct("<I")
"""Un `unsigned long` little-endian (nombre de points ou de triangles)."""


def _read_points(data: bytes, error: type[ValueError]) -> tuple[list[Point], int]:
    """Lit la partie `PointSet` au début de `data`.

    Renvoie les points et la position du premier octet qui suit. Lève
    `error` si les octets sont insuffisants ou si une coordonnée n'est pas
    finie.
    """
    if len(data) < _COUNT.size:
        raise error(f"en-tête incomplet : {len(data)} octet(s) au lieu de 4")
    (count,) = _COUNT.unpack_from(data, 0)
    end = _COUNT.size + 8 * count
    if len(data) < end:
        raise error(f"{count} points annoncés mais seulement {len(data)} octets reçus")
    flat = struct.unpack_from(f"<{2 * count}f", data, _COUNT.size)
    if not all(map(math.isfinite, flat)):
        raise error("coordonnée NaN ou infinie")
    return list(zip(flat[0::2], flat[1::2], strict=True)), end


def decode_point_set(data: bytes) -> list[Point]:
    """Décode la représentation binaire d'un `PointSet`.

    Lève `InvalidPointSetError` si l'en-tête est incomplet, si la longueur ne
    correspond pas au nombre de points annoncé, ou si une coordonnée est
    `NaN` ou infinie.
    """
    points, end = _read_points(data, InvalidPointSetError)
    if end != len(data):
        raise InvalidPointSetError(f"{len(data) - end} octet(s) en trop")
    return points


def encode_point_set(points: list[Point]) -> bytes:
    """Encode une liste de points dans le format binaire `PointSet`."""
    flat = [coordinate for point in points for coordinate in point]
    return struct.pack(f"<I{len(flat)}f", len(points), *flat)


def encode_triangles(points: list[Point], triangles: list[Triangle]) -> bytes:
    """Encode des sommets et des triangles dans le format binaire `Triangles`."""
    flat = [index for triangle in triangles for index in triangle]
    return encode_point_set(points) + struct.pack(
        f"<I{len(flat)}I", len(triangles), *flat
    )


def decode_triangles(data: bytes) -> tuple[list[Point], list[Triangle]]:
    """Décode la représentation binaire `Triangles` en `(sommets, triangles)`.

    Lève `InvalidTrianglesError` si les octets sont tronqués, en trop, ou si
    un indice ne correspond à aucun sommet.
    """
    points, offset = _read_points(data, InvalidTrianglesError)
    if len(data) < offset + _COUNT.size:
        raise InvalidTrianglesError("nombre de triangles manquant")
    (count,) = _COUNT.unpack_from(data, offset)
    offset += _COUNT.size
    if len(data) != offset + 12 * count:
        raise InvalidTrianglesError(
            f"{count} triangles annoncés, taille incohérente ({len(data)} octets)"
        )
    flat = struct.unpack_from(f"<{3 * count}I", data, offset)
    if any(index >= len(points) for index in flat):
        raise InvalidTrianglesError("indice de sommet hors limites")
    triangles = [(flat[i], flat[i + 1], flat[i + 2]) for i in range(0, len(flat), 3)]
    return points, triangles
