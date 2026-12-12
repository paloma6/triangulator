"""Micro-service de triangulation d'ensembles de points 2D.

Modules :

- `triangulator.binary` : formats binaires `PointSet` et `Triangles` ;
- `triangulator.geometry` : primitives géométriques ;
- `triangulator.triangulation` : algorithme de triangulation ;
- `triangulator.psm_client` : client HTTP vers le PointSetManager ;
- `triangulator.app` : API HTTP Flask ;
- `triangulator.demo` : démo graphique (bonus), servie sur `/`.
"""
