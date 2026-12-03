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

## `proof_23.json.gz` — commencer en (2,3) gagne aussi

- Ouverture : X en (2,3) — et donc aussi en (3,2), (3,4), (4,3) par symétrie.
- Résultat : **gain forcé du premier joueur**, 30 demi-coups au plus après l'ouverture.
- Taille : 90 566 positions, 69 185 coups d'attaque. Construit en 160 s, sans tablebase.

## `proof_22.json.gz` — commencer en (2,2) gagne aussi

- Ouverture : X en (2,2) — et donc aussi en (2,4), (4,2), (4,4) par symétrie.
- Résultat : **gain forcé du premier joueur**, 36 demi-coups au plus après l'ouverture.
- Taille : 263 179 positions, 198 054 coups d'attaque. Construit en 626 s, sans tablebase,
  avec `scripts/prove_openings.py` (la réponse la plus dure, (3,3), a demandé 261 s).

## `proof_12.json.gz` — commencer en (1,2) gagne aussi

- Ouverture : X en (1,2) — et donc aussi ses 7 cases symétriques ((1,4), (2,1), (2,5),
  (4,1), (4,5), (5,2), (5,4)).
- Résultat : **gain forcé du premier joueur**, 37 demi-coups au plus après l'ouverture.
- Taille : 785 845 positions, 587 447 coups d'attaque (3 Mo compressé). Construit en
  5 h 35 sans tablebase ; la réponse la plus dure, (1,3), avait demandé 2 h 40 de recherche.

## `proof_13.json.gz` — commencer en (1,3) gagne aussi

- Ouverture : X en (1,3) — et donc aussi en (3,1), (3,5), (5,3) par symétrie.
- Résultat : **gain forcé du premier joueur**, 41 demi-coups au plus après l'ouverture.
- Taille : 357 022 positions (1,4 Mo compressé). Construit en 5 h 31 sans tablebase, sur
  le PC (profondeur 80) ; la réponse la plus dure, (2,3), avait demandé 6 h de recherche.

## Les autres premiers coups (en cours)

Recherches du 2026-12-02 et du 2026-12-03 (`scripts/prove_openings.py`, jusqu'à **8 h
par réponse** du second joueur sur un PC 16 cœurs). Le détail est dans
`openings_state.json`.

| Premier coup | Réponses prouvées gagnantes pour le premier joueur | Réponses encore ouvertes (8 h sans preuve) |
| --- | ---: | --- |
| (1,1) | 7 sur 8 | (2,2) |
| (0,2) | 1 sur 5 | (0,1) (0,3) (1,2) (1,3) |
| (0,3) | 0 sur 5 | toutes |
| (0,1) | 0 sur 5 | toutes |
| (0,0) | 0 sur 3 | toutes |

Aucune réponse n'a été trouvée gagnante pour le second joueur. Au-delà de 8 h par
réponse, ajouter du temps ne suffit plus : il faudra une méthode de recherche plus
efficace (proof-number search, table de transposition partagée, etc.).

## Bilan

Premières cases prouvées gagnantes : **21 sur 49** ((3,3), les 4 de (2,3), les 4 de
(2,2), les 4 de (1,3), les 8 de (1,2)), chacune avec un certificat vérifié.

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
python scripts/measure_exact_depth.py --plies 16 20 24 28 32 --samples 60 --time-ms 10000
```

Mesure du 2026-12-02 (positions de parties aléatoires, budget 10 s, 4 cœurs cloud) :

| Demi-coup | Qui gagne prouvé | Valeur de chaque coup prouvée |
| ---: | ---: | ---: |
| 16 | 56/60 | 24/60 |
| 20 | 58/60 | 26/60 |
| 24 | 59/60 | 29/60 |
| 28 | 59/60 | 28/60 |
| 32 | 59/60 | 26/60 |

Avec 2 s : 5/100 au demi-coup 8, 12/100 au 10, 27/100 au 12. Le moteur sait donc presque
toujours dire qui gagne après une quinzaine de demi-coups. En revanche, il s'arrêtait dès
que la position était prouvée, sans prouver les autres coups.

L'option de requête `"prove_all": true` (avec `"exact": true`) le fait continuer jusqu'à
ce que chaque coup ait une valeur prouvée. Avec elle (`--prove-all`, 30 positions, 10 s) :
28/30 positions entièrement prouvées au demi-coup 20, et 28/30 au demi-coup 28. Les cas
restants sont surtout des nulles : sans tablebase, le moteur ne sait pas prouver une nulle.

Le livre d'ouvertures prouvé doit couvrir les demi-coups où ce taux n'est pas 100 %.
