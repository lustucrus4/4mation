"""
Auto-jeu : le champion joue contre lui-même avec la recherche MCTS (mcts.py).

- départs variés : 1er coup tiré au hasard parmi les 49 cases, puis 0 à 2 coups au
  hasard (non enregistrés) ;
- bruit de Dirichlet à la racine, température 1 sur les `temp_plies` premiers coups
  cherchés, puis le coup le plus visité ;
- dès qu'une position est dans la tablebase (<= 12 cases vides), la partie s'arrête
  avec le résultat exact ;
- règle : joueur sans coup légal sur plateau non plein = nulle.

Sortie : un .npz par lot de parties :
  x (n,4,7,7) uint8, pi (n,49) float16 (visites), value (n,) int8 (0 gain, 1 nulle,
  2 perte pour le trait), ply (n,) int8, empty (n,) int8.

  python selfplay.py --ck champions/gen_000.pt --games 256 --out selfplay/gen_000 --tag w0
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch

from common import DEFAULT_DB, legal_mask
from mcts import Evaluator, TablebaseOracle, advance, choose, make_root, run_search, visit_policy
from model import load_checkpoint


class Game:
    def __init__(self, rng, random_plies):
        self.board = np.zeros((7, 7), dtype=np.int8)
        self.player = 1
        self.lm = None
        self.records = []  # (x, pi, player, ply, empty)
        self.winner = None  # 1, 2 ou 0 (nulle)
        self.done = False
        self.ply = 0
        # coups au hasard du départ (le 1er parmi les 49 cases)
        for _ in range(random_plies):
            legal = np.flatnonzero(legal_mask(self.board, self.player, self.lm))
            mv = int(rng.choice(legal))
            self.play_raw(mv)
            if self.done:
                break
        self.root = None

    def play_raw(self, mv):
        from common import is_win

        r, c = divmod(mv, 7)
        self.board[r, c] = self.player
        self.ply += 1
        if is_win(self.board, r, c):
            self.winner, self.done = self.player, True
            return
        self.lm = (r, c)
        self.player = 3 - self.player
        if not (self.board == 0).any() or not legal_mask(self.board, self.player, self.lm).any():
            self.winner, self.done = 0, True


def finish_from_root(g: Game):
    """La racine est terminale (gain/nulle/exacte) : fixe le vainqueur."""
    v = g.root.value  # du point de vue du joueur au trait
    if v > 0.5:
        g.winner = g.player
    elif v < -0.5:
        g.winner = 3 - g.player
    else:
        g.winner = 0
    g.done = True


def play_games(evaluator, oracle, n_games, sims, rng, temp_plies=10, max_random=2):
    games = []
    for _ in range(n_games):
        k = 1 + int(rng.integers(0, max_random + 1))
        games.append(Game(rng, k))
    for g in games:
        if not g.done:
            g.root = make_root(g.board, g.player, g.lm, oracle, use_oracle=True)
            if g.root.terminal:
                finish_from_root(g)
    while True:
        active = [g for g in games if not g.done]
        if not active:
            break
        roots = [g.root for g in active]
        run_search(roots, sims, [evaluator] * len(roots), oracle, rng=rng, noise=True)
        for g in active:
            r = g.root
            pi = visit_policy(r)
            x = r.x if r.x is not None else None
            from common import encode_planes

            x = encode_planes(g.board, g.player, g.lm)
            g.records.append((x, pi, g.player, g.ply, r.empty))
            searched = len(g.records)
            mv = choose(r, 1.0 if searched <= temp_plies else 0.0, rng)
            g.root = advance(r, mv, oracle)
            g.play_raw(mv)
            if g.done:
                continue
            if g.root.terminal:
                finish_from_root(g)
    return games


def games_to_arrays(games):
    xs, pis, vals, plies, empt = [], [], [], [], []
    for g in games:
        for x, pi, pl, ply, e in g.records:
            xs.append(x)
            pis.append(pi)
            if g.winner == 0:
                vals.append(1)
            else:
                vals.append(0 if g.winner == pl else 2)
            plies.append(ply)
            empt.append(e)
    if not xs:
        return None
    return {
        "x": np.stack(xs).astype(np.uint8),
        "pi": np.stack(pis).astype(np.float16),
        "value": np.array(vals, dtype=np.int8),
        "ply": np.array(plies, dtype=np.int8),
        "empty": np.array(empt, dtype=np.int8),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ck", required=True)
    ap.add_argument("--games", type=int, default=256, help="parties au total pour ce processus")
    ap.add_argument("--batch", type=int, default=128, help="parties jouées en parallèle")
    ap.add_argument("--sims", type=int, default=200)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tag", default="w0")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--solver-leaf", type=int, default=0, help="résolution exacte des feuilles <= N cases vides (0 = non)")
    ap.add_argument("--solver-root", type=int, default=0, help="résolution exacte de la position jouée <= N cases vides (0 = non)")
    a = ap.parse_args()

    torch.set_num_threads(1)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    ev = Evaluator(load_checkpoint(a.ck, dev), dev)
    oracle = TablebaseOracle(a.db, solver_leaf_max=a.solver_leaf, solver_root_max=a.solver_root)
    rng = np.random.default_rng(a.seed)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    done = 0
    part = 0
    while done < a.games:
        n = min(a.batch, a.games - done)
        path = out / f"{a.tag}_part{part:03d}.npz"
        if path.exists():  # reprise après coupure : lot déjà fait
            done += n
            part += 1
            continue
        t0 = time.time()
        games = play_games(ev, oracle, n, a.sims, rng)
        arr = games_to_arrays(games)
        res = {"X": sum(g.winner == 1 for g in games), "O": sum(g.winner == 2 for g in games),
               "nulle": sum(g.winner == 0 for g in games)}
        if arr is not None:
            tmp = path.with_suffix(".tmp.npz")
            np.savez_compressed(tmp, **arr)
            tmp.replace(path)
        done += n
        part += 1
        print(json.dumps({"lot": part, "parties": n, "positions": 0 if arr is None else len(arr["value"]),
                          "resultats": res, "secondes": round(time.time() - t0, 1),
                          "tb_hits": oracle.hits, "tb_miss": oracle.misses, "resolues": oracle.solved}), flush=True)


if __name__ == "__main__":
    main()
