# Preuves vérifiables

Chaque fichier `proof_*.json.gz` est un **arbre de preuve** : pour chaque position où
l'attaquant doit jouer, le coup qui gagne ; pour chaque position du défenseur, **tous**
ses coups légaux sont couverts implicitement (le vérificateur les énumère lui-même).

## `proof_33.json.gz` — le premier joueur gagne en commençant au centre

- Ouverture : X en (3,3).
- Résultat : **gain forcé du premier joueur**, quelle que soit la défense, en 29 demi-coups
  au plus (28 après le coup central).
- Taille : 56 765 positions, 43 789 coups d'attaque (233 Ko compressé).
- Construit le 2026-12-02 avec `4mation-engine` **sans tablebase** (43 s).

Conséquence : 4mation sur 7×7 est **résolu faiblement** — avec un jeu parfait, le
premier joueur gagne.

## Vérifier soi-même

```bash
python scripts/prove_tree.py verify script/solver/proofs/proof_33.json.gz
# verify : OK, gain forcé prouvé — 56765 positions vérifiées, 27 demi-coups au plus après l'ouverture
```

La vérification ne lance **pas** le moteur Rust. Elle n'utilise que les règles Python
(`script/game/game_logic.py`) et contrôle à chaque position :

1. que le coup enregistré pour l'attaquant est légal ;
2. que **tous** les coups légaux du défenseur ont été suivis, et qu'aucun ne gagne ni ne
   fait nulle ;
3. que chaque branche se termine par un alignement de quatre de l'attaquant ;
4. que les deux implémentations Python des coups légaux (`GameLogic.is_valid_action` et
   `GameState.get_valid_actions`, celle qu'affiche le site) donnent exactement les mêmes
   coups.

Un coup faux dans le fichier, ou un coup de défense oublié par le moteur, ferait échouer
la vérification (testé : retirer un seul coup du fichier la fait échouer).

## Reconstruire

```bash
cd script/solver_rust && cargo build --release --bin 4mation-engine && cd ../..
python scripts/prove_tree.py build --opening 3,3 --out script/solver/proofs/proof_33.json.gz
```

## Mesurer la profondeur du calcul exact en direct

```bash
python scripts/measure_exact_depth.py --plies 8 10 12 14 16 18 20 --samples 100 --time-ms 2000
```

Donne, par demi-coup, la part de positions aléatoires que le moteur prouve en moins de
2 s. Le livre d'ouvertures prouvé doit couvrir les demi-coups où ce taux n'est pas 100 %.
