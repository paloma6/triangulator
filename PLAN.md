# Plan de tests — Triangulator

Ce document décrit les tests que je prévois de mettre en place pour le
micro-service `Triangulator`, avant d'écrire la moindre ligne d'implémentation
(démarche *test first*). Pour chaque famille de tests, il explique **quoi**
tester, **pourquoi** et **comment**.

## 1. Découpage du composant (ce qui va être testé)

Pour pouvoir tester chaque partie isolément, le code sera découpé en modules
indépendants :

| Module | Responsabilité |
|---|---|
| `binary` (codec) | Conversion `bytes` ⇄ `PointSet` et `Triangles` ⇄ `bytes` |
| `geometry` | Primitives géométriques (orientation, aire, cercle circonscrit, enveloppe convexe) |
| `triangulation` | Algorithme de triangulation pur (liste de points → liste de triangles) |
| `psm_client` (PointSetManager) | Appel HTTP au `PointSetManager` et traduction de ses erreurs |
| `app` (API Flask) | Route `GET /triangulation/{pointSetId}`, orchestration et codes HTTP |

L'algorithme et le codec ne connaissent ni Flask ni HTTP : ils sont testables
avec de simples appels de fonctions. Le client vers le `PointSetManager` est
injecté dans l'application, ce qui permet de le remplacer par un faux lors des
tests de l'API.

## 2. Organisation des tests

```
tests/
├── conftest.py              # fixtures communes (app Flask, faux PSM)
├── helpers.py               # oracle de triangulation, codec de référence, jeux de points
├── unit/
│   ├── test_binary.py       # codec PointSet / Triangles
│   ├── test_geometry.py     # primitives géométriques
│   ├── test_triangulation.py
│   ├── test_psm_client.py   # client HTTP vers le PointSetManager
│   └── test_helpers.py      # vérifie que l'oracle détecte bien les erreurs
├── api/
│   ├── test_triangulator_api.py
│   └── test_integration.py  # vrai HTTP contre un faux PointSetManager local
└── perf/
    ├── test_perf_binary.py
    └── test_perf_triangulation.py
```

- Les tests de performance sont marqués `@pytest.mark.perf` (marqueur déclaré
  dans `pyproject.toml`), ce qui permet de les exclure avec `-m "not perf"`.
- Les cas similaires sont regroupés avec `@pytest.mark.parametrize` pour garder
  des tests lisibles et ajouter facilement des cas.
- Aucune dépendance en dehors de `requirements.txt` / `dev_requirements.txt` :
  les mocks utilisent `unittest.mock` et `monkeypatch` (bibliothèque standard
  et pytest).

## 3. Tests du format binaire

**Pourquoi :** c'est le contrat entre les composants. Une erreur d'un octet
casse toute la chaîne, et ces données viennent de l'extérieur (donc peuvent
être corrompues).

**Choix à fixer et à tester :** le sujet ne précise pas l'ordre des octets ;
j'utiliserai le **little-endian** (`struct` avec `<I` et `<f`) et je le
documenterai. Les `float` sont sur 32 bits, donc les valeurs comparées dans les
tests seront elles-mêmes passées par `float32` (pas de comparaison avec des
`float64` qui échouerait à cause de la précision).

### Décodage d'un `PointSet`
- Ensemble vide (`N = 0`, 4 octets) → liste vide.
- Un point, plusieurs points : coordonnées positives, négatives, zéro,
  très grandes et très petites valeurs.
- Vérification octet par octet sur un exemple construit à la main (pour ne pas
  tester l'encodeur avec lui-même uniquement).
- **Cas d'erreur** (doivent lever une exception dédiée, ex. `InvalidPointSetError`) :
  - moins de 4 octets (en-tête incomplet) ;
  - `N` annonce plus de points que les octets disponibles ;
  - octets en trop après les `N` points ;
  - longueur qui n'est pas `4 + 8·N` ;
  - coordonnées `NaN` ou `±inf` (refusées, car elles cassent les calculs géométriques).

### Encodage de `Triangles`
- Taille exacte : `4 + 8·N + 4 + 12·T` octets.
- Partie « sommets » strictement identique à l'encodage du `PointSet`.
- Indices écrits dans l'ordre et en `unsigned long`.
- Zéro triangle (moins de 3 points) → section triangles réduite à `T = 0`.

### Aller-retour
- `decode(encode(x)) == x` pour plusieurs jeux de données (aléatoires avec une
  graine fixe, pour que les tests restent reproductibles).

## 4. Tests de l'algorithme de triangulation

**Pourquoi :** c'est le cœur métier. Comme plusieurs triangulations valides
existent pour un même ensemble de points, je ne comparerai pas le résultat à
une liste figée de triangles : je vérifierai des **propriétés** que toute
triangulation correcte doit respecter. Une fonction utilitaire
`assert_valid_triangulation(points, triangles)` sera écrite dans les tests et
réutilisée partout. Cet oracle est lui-même testé (`tests/unit/test_helpers.py`)
sur des triangulations volontairement fausses, pour s'assurer qu'il les
détecte : un oracle trop permissif rendrait tous les autres tests inutiles.

### Propriétés vérifiées
1. **Indices valides** : chaque indice est dans `[0, N-1]`, et les 3 indices
   d'un triangle sont distincts.
2. **Triangles non dégénérés** : aire strictement positive (pas de triangle
   plat formé de points alignés).
3. **Tous les points sont utilisés** (sauf les doublons, voir plus bas).
4. **Nombre de triangles** : pour `n` points non tous alignés dont `h` sur
   l'enveloppe convexe, on doit obtenir exactement `2n − h − 2` triangles.
5. **Couverture** : la somme des aires des triangles est égale à l'aire de
   l'enveloppe convexe (à une tolérance près), ce qui, combiné à l'absence de
   chevauchement, montre que le domaine est entièrement couvert.
6. **Pas de chevauchement** : aucune paire d'arêtes ne se croise en dehors de
   leurs extrémités (vérification en O(n²), réservée aux petits jeux de tests).
7. **Delaunay** (si l'algorithme choisi est Bowyer-Watson) : aucun point n'est
   strictement à l'intérieur du cercle circonscrit d'un triangle.

### Cas testés
| Cas | Résultat attendu |
|---|---|
| 0, 1 ou 2 points | aucun triangle, pas d'erreur |
| 3 points non alignés | 1 triangle |
| 3 points alignés / tous les points alignés | aucun triangle |
| Carré (4 points) | 2 triangles |
| Carré + point central | 4 triangles |
| Polygone convexe régulier à `n` sommets | `n − 2` triangles |
| Points cocycliques (cas limite pour Delaunay) | triangulation valide quelle qu'elle soit |
| Points en double | doublons ignorés ou fusionnés, résultat valide |
| Grille régulière (beaucoup de points alignés et cocycliques) | propriétés 1 à 6 respectées |
| Coordonnées très grandes / très proches | résultat valide (robustesse numérique) |
| Nuage aléatoire (graine fixe) de 10 à 200 points | propriétés 1 à 7 respectées |
| Même entrée dans un ordre différent | même nombre de triangles |

Les tests unitaires sur les utilitaires géométriques (orientation de 3 points,
test « dans le cercle », aire, enveloppe convexe) seront aussi écrits
séparément : s'ils sont faux, tout le reste l'est.

## 5. Tests du client vers le `PointSetManager`

**Pourquoi :** c'est la frontière la plus fragile du service ; le sujet insiste
sur le fait que beaucoup de choses peuvent mal se passer hors du *happy path*.

**Comment :** l'appel réseau (`urllib.request.urlopen`, la bibliothèque
standard, pour ne pas ajouter de dépendance) est remplacé par un mock qui
simule chaque réponse possible.

| Réponse simulée du PointSetManager | Comportement attendu du client |
|---|---|
| 200 + binaire valide | renvoie la liste de points décodée |
| 200 + binaire corrompu | lève une erreur « données invalides » |
| 404 | lève `PointSetNotFound` |
| 400 | lève une erreur « requête invalide » |
| 503 | lève `PointSetManagerUnavailable` |
| Connexion refusée / hôte inconnu | lève `PointSetManagerUnavailable` |
| Timeout | lève `PointSetManagerUnavailable` (un timeout est toujours configuré) |
| Code inattendu (500, 418…) | lève `PointSetManagerUnavailable` |

On vérifie aussi que l'URL appelée est bien `{base_url}/pointset/{id}` et que
l'URL de base vient de la configuration (variable d'environnement), pas d'une
valeur codée en dur.

## 6. Tests de l'API du Triangulator

**Pourquoi :** vérifier que le service respecte exactement le contrat décrit
dans `api/triangulator.yml`, de bout en bout.

**Comment :** avec le client de test Flask (`app.test_client()`), en
remplaçant le client du `PointSetManager` par un faux configurable via une
fixture. Aucun vrai réseau n'est utilisé.

### Cas nominal
- `GET /triangulation/<uuid valide>` → **200**, `Content-Type:
  application/octet-stream`, corps décodable en `Triangles`, triangulation
  valide (on réutilise `assert_valid_triangulation`).
- Les sommets renvoyés sont bien ceux fournis par le `PointSetManager`.
- Le bon `pointSetId` a été transmis au `PointSetManager`.

### Cas d'erreur (code HTTP + corps JSON `{"code", "message"}`)
| Situation | Code attendu |
|---|---|
| `pointSetId` qui n'est pas un UUID (`abc`, `123`, UUID tronqué) | 400 |
| `PointSetManager` répond 404 | 404 |
| `PointSetManager` injoignable, en timeout ou qui répond 503 | 503 |
| `PointSetManager` renvoie un binaire corrompu | 500 |
| `PointSetManager` répond 400 (l'UUID a pourtant été validé : incohérence interne) | 500 |
| L'algorithme lève une exception inattendue | 500 |
| Méthode non supportée (`POST`, `DELETE`) | 405 |
| Route inconnue | 404 |

Pour chaque erreur, on vérifie que le corps est du JSON contenant bien les
champs obligatoires `code` et `message`, et que le `PointSetManager` n'est
**pas** appelé quand l'UUID est invalide (on échoue tôt).

### Test d'intégration
Un test qui démarre un vrai faux `PointSetManager` Flask sur un port local et
fait tourner le Triangulator contre lui, pour valider le chemin HTTP réel
(sans mock du réseau). Ce test reste rapide et fait partie des tests unitaires.

## 7. Tests de performance

**Pourquoi :** la triangulation (selon l'algorithme, O(n log n) à O(n²)) et le
codec binaire peuvent devenir coûteux sur de gros ensembles.

**Comment :** des tests marqués `@pytest.mark.perf`, mesurés avec
`time.perf_counter` (pas de dépendance supplémentaire), avec des données
générées par une graine fixe. Chaque mesure est répétée plusieurs fois et on
garde la médiane pour limiter le bruit.

Mesures prévues :
- **Codec** : encodage et décodage pour 10, 1 000, 100 000 et 1 000 000 de points.
- **Triangulation** : 10, 100, 1 000, 10 000 points, avec plusieurs
  distributions (uniforme, points sur un cercle, grille, points très
  regroupés), car le comportement de l'algorithme en dépend.
- **API de bout en bout** : temps de réponse d'une requête complète pour un
  ensemble de taille moyenne (faux `PointSetManager`).
- **Évolution de la complexité** : on vérifie que le temps ne grandit pas plus
  vite que prévu quand la taille est multipliée par 10 (par exemple pas plus de
  ×30 pour un algorithme attendu en O(n log n)), plutôt que des seuils absolus
  qui dépendent de la machine.

Les temps mesurés sont affichés (`-s` ou rapport) pour pouvoir les commenter
dans le `RETEX.md`.

## 8. Couverture, qualité et documentation

- **Couverture** : objectif 100 % des lignes et des branches
  (`coverage run --branch`) sur le code du service, tests de performance
  exclus du calcul. La couverture sert à repérer le code non testé, pas comme
  preuve de qualité : chaque test doit vérifier un comportement précis (pas de
  test sans assertion).
- **Lint** : `ruff check` doit passer sans erreur sur le code **et** les tests,
  avec les règles du `pyproject.toml` (dont `D`, qui impose les docstrings).
- **Documentation** : `pdoc3` génère la doc HTML à partir des docstrings.

## 9. Commandes `make`

| Cible | Commande prévue |
|---|---|
| `make test` | `pytest` |
| `make unit_test` | `pytest -m "not perf"` |
| `make perf_test` | `pytest -m perf` |
| `make coverage` | `coverage run --branch -m pytest -m "not perf"` puis `coverage report -m` et `coverage html` |
| `make lint` | `ruff check .` |
| `make doc` | `pdoc3 --html --force -o docs triangulator` |

## 10. Ordre de mise en place

1. Configuration : `Makefile`, marqueur `perf`, structure des dossiers, fixtures.
2. Tests du codec binaire (les plus simples, et tout le reste en dépend).
3. Tests des utilitaires géométriques puis de la triangulation.
4. Tests du client `PointSetManager` avec mocks.
5. Tests de l'API, puis le test d'intégration.
6. Tests de performance.

À la fin de l'étape 4 du TP, tous ces tests existeront et échoueront (il n'y
aura pas encore d'implémentation) ; ils serviront ensuite de guide pour le
développement.
