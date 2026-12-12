# Retour d'expérience — Triangulator

Ce document revient sur le déroulement du projet : ce qui a bien fonctionné,
ce qui a moins bien fonctionné, en quoi le plan initial (`PLAN.md`) était
bon ou mauvais, et ce que je ferais autrement avec le recul.

## 1. Bilan en chiffres
- Tests : 239 (209 unitaires / API / intégration, 30 de performance), tous au vert
- Couverture : 100 % des lignes du package
- Qualité : `ruff check` sans aucune remarque, docstrings partout
- Triangulation de 10 000 points : ~0,35 s (distribution uniforme) 
- Complexité mesurée (x10 points) : x15 en temps, compatible avec du O(n log n)

## 2. Ce que je pense avoir bien fait

### Une démarche réellement « test first »
Tous les tests ont été écrits avant l'implémentation, dans l'ordre prévu par
le plan (configuration, codec, géométrie, triangulation, client, API,
performance). Au moment d'implémenter, j'avais donc une spécification
exécutable : chaque module était terminé quand ses tests passaient. Cela a
aussi évité de « tester ce que le code fait » au lieu de « tester ce que le
code doit faire ».

### Tester des propriétés plutôt qu'un résultat figé
Pour un même ensemble de points, plusieurs triangulations sont correctes. Au
lieu de comparer à une liste de triangles écrite à la main (fragile et
dépendante de l'algorithme), j'ai écrit un oracle,
`assert_valid_triangulation`, qui vérifie des propriétés que toute
triangulation correcte doit respecter : indices valides, pas de triangle
plat, tous les points utilisés, nombre de triangles égal à `2n − h − 2`, aire
égale à celle de l'enveloppe convexe, pas de chevauchement, critère de
Delaunay. C'est ce choix qui a permis de changer complètement d'approche
algorithmique en cours de route sans réécrire un seul test.

### Tester l'oracle lui-même
Un oracle trop permissif rendrait tous les tests de triangulation inutiles.
`tests/unit/test_helpers.py` lui fournit donc des triangulations
volontairement fausses (point oublié, chevauchement, triangle plat,
triangulation non Delaunay…) et vérifie qu'il les rejette. Ce réflexe s'est
révélé utile, puisque l'oracle a lui-même eu un bug (voir section 3).

### Ne pas tester l'implémentation avec elle-même
Les tests du codec comparent le résultat à des octets écrits à la main, et
les tests d'API décodent les réponses avec un décodeur de référence propre
aux tests. Un encodeur et un décodeur faux de la même manière (par exemple
avec le mauvais ordre des octets) ne peuvent donc pas se valider entre eux.

### Isoler chaque couche
Le découpage en modules (codec, géométrie, triangulation, client, API) et
l'injection du client du PointSetManager dans `create_app` ont rendu chaque
partie testable seule : fonctions pures pour l'algorithme, mock de `urlopen`
pour le client, faux client pour l'API. Le test d'intégration avec un vrai
serveur HTTP local vient compléter les mocks, en vérifiant ce qu'ils ne
peuvent pas couvrir (URL réelle, vraie erreur réseau).

### Des tests de performance qui ne dépendent pas de la machine
Plutôt que des seuils absolus (« moins de 100 ms »), qui échouent sur une
machine plus lente, les tests comparent le temps pour n et 10n points. Ce
rapport mesure la complexité de l'algorithme, ce qui est la vraie question.
Ce test a d'ailleurs prouvé son utilité : une première version naïve de
l'algorithme (parcours de tous les triangles à chaque insertion) donnait
x73, et il l'a détectée.

## 3. Ce qui s'est moins bien passé

Pour éviter les erreurs d'arrondi, l'oracle considérait comme plat tout
triangle dont l'aire était inférieure à une tolérance proportionnelle à la
taille du nuage de points. Sur des nuages réalistes (points sur un cercle,
rectangle très fin), des triangles parfaitement valides mais très fins
étaient rejetés. Je l'ai vérifié en recalculant leur orientation en
arithmétique exacte (`fractions.Fraction`) : aucun n'était plat. L'oracle
utilise désormais ce calcul exact, et un test de non-régression empêche le
problème de revenir.

Une tolérance « au hasard » dans un test est une hypothèse cachée.
Quand le calcul exact est possible et pas trop coûteux, il vaut mieux
l'utiliser.

## 4. Le plan initial : bilan

Ce qui était bon :
- l'ordre de mise en place (des briques les plus simples vers l'API), qui a
  permis d'avancer module par module ;
- le choix de tester des propriétés pour la triangulation ;
- l'inventaire des cas d'erreur de l'API et du client, qui a été implémenté
  presque tel quel ;
- la séparation des tests de performance par un marqueur `perf`, et la
  mesure par rapports plutôt que par seuils absolus ;
- les choix explicites sur les zones floues du sujet : little-endian, 200
  avec zéro triangle pour moins de trois points ou des points alignés, 500
  pour un binaire corrompu.

Ce qui était insuffisant :
- les cas presque dégénérés étaient absents, alors que ce sont les plus
  révélateurs pour un algorithme géométrique.

## 5. Ce que je ferais autrement

1. Intégrer dès le plan des cas presque dégénérés : points presque
   alignés, enveloppe presque plate, nuages à des échelles très différentes.
2. Utiliser des prédicats géométriques exacts dès le départ, dans
   l'oracle, voire dans l'implémentation, plutôt que de découvrir les
   problèmes d'arrondi en cours de route.
3. Faire plus de tests aléatoires : générer automatiquement beaucoup de
   nuages de points différents et vérifier l'oracle sur chacun. Les bugs de
   cette version ont été trouvés de cette manière, en dehors de la suite de
   tests, avant d'être ajoutés comme tests de non-régression.
4. Calibrer les tests de performance sur une première mesure avant de
   fixer leurs seuils.

## 6. Bonus : démo graphique

En plus de l'API demandée, j'ai ajouté une démo graphique, accessible sur `/`
avec `make run`. Elle permet de placer des points à la souris et de voir leur
triangulation, avec l'affichage optionnel des cercles circonscrits pour
visualiser le critère de Delaunay. Elle passe par une route séparée
(`POST /demo/triangulation`) qui n'utilise pas le PointSetManager, et elle
est testée comme le reste du code. Son ajout a nécessité de modifier un
test existant : `GET /` renvoyait 404 et sert désormais la page.

## 7. Conclusion

Le principal enseignement de ce projet est que les tests écrits avant le code
ne sont pas une spécification figée : ils ont évolué trois fois au contact de
la réalité (oracle, seuil de performance, cas difficiles). Mais c'est parce
qu'ils existaient avant le code que ces problèmes ont été trouvés et corrigés
proprement, au lieu de passer inaperçus.
