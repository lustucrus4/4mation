"""
Ouvertures équilibrées pour le tournoi : positions dont la NULLE est prouvée par les
certificats (feat/preuve-centre), pour les deux camps à la fois :
  - le joueur au trait a un coup de non-perte dans le livre ;
  - quel que soit ce coup, l'autre joueur garde lui aussi la non-perte (chaque réponse
    mène à une position de son livre).

  python balanced.py      -> data/balanced.json (suites de coups, une par classe de symétrie)
"""

from __future__ import annotations

import json
from collections import Counter

import numpy as np

from common import DATA_DIR, SYM_PERM, is_win, legal_mask

PATH = DATA_DIR / "balanced.json"


def canon(board, player, li):
    flat = board.reshape(-1)
    best = None
    for s in range(8):
        fs = np.empty(49, np.int8)
        fs[SYM_PERM[s]] = flat
        k = fs.tobytes() + bytes([player, int(SYM_PERM[s, li])])
        best = k if best is None or k < best else best
    return best


def proven_draw(nl, board, player, lm):
    """Vrai si la nulle est prouvée (position non terminale, `player` au trait)."""
    if nl.move(board, player, lm) is None:
        return False
    for m in np.flatnonzero(legal_mask(board, player, lm)).tolist():
        rc = divmod(m, 7)
        b = board.copy()
        b[rc] = player
        if is_win(b, *rc):
            return False
        if not (b == 0).any() or not legal_mask(b, 3 - player, rc).any():
            continue  # nulle immédiate
        if nl.move(b, 3 - player, rc) is None:
            return False
    return True


def build(min_ply=2, max_ply=14, per_ply=4000, seed=0):
    from proofs import NonLossBook

    nl = NonLossBook()
    rng = np.random.default_rng(seed)
    level = {}
    for f in range(49):
        b = np.zeros((7, 7), np.int8)
        b[divmod(f, 7)] = 1
        if proven_draw(nl, b, 2, divmod(f, 7)):
            level.setdefault(canon(b, 2, f), [f])
    out = []
    print("coup 1 :", len(level), flush=True)
    for ply in range(2, max_ply + 1):
        nxt = {}
        for seq in level.values():
            b = np.zeros((7, 7), np.int8)
            for k, m in enumerate(seq):
                b[divmod(m, 7)] = 1 + k % 2
            p = 1 + len(seq) % 2
            for m in np.flatnonzero(legal_mask(b, p, divmod(seq[-1], 7))).tolist():
                c = b.copy()
                c[divmod(m, 7)] = p
                if is_win(c, *divmod(m, 7)) or not legal_mask(c, 3 - p, divmod(m, 7)).any():
                    continue
                k = canon(c, 3 - p, m)
                if k not in nxt and proven_draw(nl, c, 3 - p, divmod(m, 7)):
                    nxt[k] = seq + [int(m)]
        keys = sorted(nxt)
        if len(keys) > per_ply:
            keys = [keys[i] for i in rng.permutation(len(keys))[:per_ply]]
        level = {k: nxt[k] for k in keys}
        print(f"coup {ply} : {len(nxt)} positions de nulle prouvée", flush=True)
        if ply >= min_ply:
            out += list(level.values())
        if not level:
            break
    PATH.write_text(json.dumps(out), encoding="utf-8")
    print(len(out), "ouvertures ;", dict(Counter(len(s) for s in out)))


def openings(n_pairs, rng):
    """n_pairs ouvertures, réparties sur les longueurs disponibles, sous une symétrie au hasard."""
    by = {}
    for s in json.loads(PATH.read_text(encoding="utf-8")):
        by.setdefault(len(s), []).append(s)
    pools = {k: [v[i] for i in rng.permutation(len(v))] for k, v in by.items()}
    ops = []
    while len(ops) < n_pairs:
        before = len(ops)
        for k in sorted(pools):
            if pools[k] and len(ops) < n_pairs:
                sym = SYM_PERM[int(rng.integers(8))]
                ops.append([int(sym[m]) for m in pools[k].pop()])
        if len(ops) == before:
            raise ValueError(f"seulement {before} ouvertures équilibrées disponibles")
    return ops


STARTS = DATA_DIR / "balanced_starts.npz"


def build_starts(lo=19, hi=20, max_iter=72):
    """Positions d'auto-jeu ANCIENNES (hors de la fenêtre d'entraînement actuelle) dont la
    nulle est prouvée par résolution exacte (label_exact.py) -> data/balanced_starts.npz"""
    from pathlib import Path

    run = Path(__file__).resolve().parent / "run"
    seen, boards, players, lasts = set(), [], [], []
    for f in sorted(run.glob("selfplay/iter_*/*.exact.npy")):
        if int(f.parent.name.split("_")[1]) > max_iter:
            continue
        ex = np.load(f)
        d = np.load(f.with_name(f.name.replace(".exact.npy", ".npz")))
        x, empty = d["x"], d["empty"]
        for i in np.flatnonzero((ex == 1) & (empty >= lo) & (empty <= hi)):
            player = 1 + int(49 - empty[i]) % 2
            b = (x[i, 0] * player + x[i, 1] * (3 - player)).astype(np.int8)
            li = int(x[i, 3].reshape(-1).argmax())
            k = canon(b, player, li)
            if k in seen:
                continue
            seen.add(k)
            boards.append(b); players.append(player); lasts.append(li)
    np.savez_compressed(STARTS, board=np.stack(boards), player=np.array(players), last=np.array(lasts))
    print(f"{len(boards)} positions de départ de nulle prouvée")


def starts(n, rng):
    d = np.load(STARTS)
    if n > len(d["player"]):
        raise ValueError(f"seulement {len(d['player'])} positions équilibrées disponibles")
    idx = rng.permutation(len(d["player"]))[:n]
    return [(d["board"][i], int(d["player"][i]), divmod(int(d["last"][i]), 7)) for i in idx]


if __name__ == "__main__":
    build()
    build_starts()
