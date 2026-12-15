# Maquette cliquable du site (refonte de l'interface)

Générateur de la maquette publiée sur le canevas Claude
(https://claude.ai/artifact/XAhH7KjvYouJEKLTcWrhqh, page « Maquette du site »).

- `proto/lib.py` : socle commun (couleurs, en-tête, plateau, barres, courbe).
- `proto/jouer.py` : écran Jouer, avec le choix du niveau et du camp et un plateau jouable.
- `proto/pages1.py`, `pages2.py`, `pages3.py` : les autres écrans.
- `proto/build.py` : reconstruit tous les écrans dans `canvas/project/` et l'index `canvas.json`.

```
cd maquette/proto
python build.py
```

Les fichiers `Main`, `Atelier`, `Nuit`, `Cubes` et `Mat` de `canvas/project/` sont les
premières propositions, écrites à la main et gardées pour mémoire.
