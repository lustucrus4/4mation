# Cerveau 4mation (réseau valeur + politique)

Un petit réseau de neurones qui apprend, à partir de la tablebase exacte, à dire
pour une position : **gain / nulle / perte** pour le joueur au trait (valeur), et
**quel coup jouer** (politique). Tout tourne sur ce PC ; rien n'est envoyé au VPS.

Plus tard, il servira à : la barre de victoire en trois parts (X / nulle / O), un bot
plus fort, et une boucle champion contre challenger en auto-apprentissage.

## Installation (une fois)

PyTorch avec CUDA, dans un environnement à part (le Python global et l'API ne
changent pas) :

```powershell
cd script\brain
python -m venv .venv
.venv\Scripts\python.exe -m pip install numpy
.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cu130
```

(La carte RTX 5070 est de génération Blackwell : il faut un PyTorch compilé avec
CUDA 12.8 ou plus ; prendre l'index `cu130`, sinon pip installe la version sans CUDA.)

## Étapes

```powershell
cd script\brain
# 1. Vérifier le format de la base (lecture seule, 1000 positions)
.venv\Scripts\python.exe verify_format.py --n 1000
# 2. Extraire l'échantillon (2 M positions + livre d'ouverture exact) -> data\
.venv\Scripts\python.exe export_dataset.py --total 2000000
# 3. Entraîner (durée en minutes) -> checkpoints\
.venv\Scripts\python.exe train.py --minutes 15
# 4. Mesurer sur le jeu de test -> checkpoints\eval.json
.venv\Scripts\python.exe evaluate.py
```

## Fichiers

| Fichier | Rôle |
|---|---|
| `common.py` | décodage des positions, règles (coups légaux, alignement), plans d'entrée, symétries ; ouverture de la base en lecture seule |
| `verify_format.py` | vérifie que plateau + dernier coup redonnent le hash et que W/D/L est cohérent avec les positions filles |
| `export_dataset.py` | échantillon équilibré par couche (1 à 10 cases vides) et par résultat ; 2 % mis à part pour le test |
| `dataset.py` | chargement des `.npz`, augmentation par les 8 symétries |
| `model.py` | réseau résiduel (6 blocs, 64 canaux), tête valeur 3 classes, tête politique 49 cases masquée par les coups légaux |
| `train.py` | entraînement (journal `checkpoints/log.csv`, sauvegardes `last.pt` / `best.pt`) |
| `evaluate.py` | précision du résultat et du coup, « coup juste » vérifié dans la base, calibrage |

`data/`, `checkpoints/` et `.venv/` ne vont pas dans git.

## Entrées et cibles du réseau

- 4 plans 7×7 : pierres du joueur au trait, pierres adverses, coups légaux (ils
  dépendent du dernier coup), dernier coup.
- Valeur : 3 classes, du point de vue du joueur au trait (rappel : sans coup légal sur
  un plateau non plein, c'est nulle).
- Politique : le `best_move` de la base.

## Sécurité de la base

La tablebase (`script/solver/data/tablebase_regle_nulle.db`) n'est ouverte qu'en
lecture seule (`file:...?mode=ro`, `query_only`), avec des requêtes courtes par page
(`WHERE empty_cells=? AND hash>? ORDER BY hash LIMIT n`) pour ne pas gêner le calcul
qui écrit dedans.

## Limites actuelles

- Les données ne couvrent que les fins de partie (1 à 10 cases vides) et le livre
  d'ouverture prouvé : le milieu de partie viendra de l'auto-jeu.
