"""
Tournoi entre deux cerveaux (challenger contre champion), avec la recherche MCTS.

Ouvertures variées et équilibrées : chaque ouverture (1er coup tiré parmi les 49
cases, puis un 2e coup au hasard) est jouée deux fois, chaque cerveau prenant X une
fois. Pas de bruit ; coup le plus visité. Une position trouvée dans la tablebase
termine la partie avec son résultat exact.

  python arena.py --a champions/gen_001.pt --b champions/gen_000.pt --games 200 --sims 200
"""

from __future__ import annotations

import argparse
import json
import time

import numpy as np
import torch

from common import DEFAULT_DB, is_win, legal_mask
from mcts import Evaluator, TablebaseOracle, advance, choose, make_root, run_search
from model import load_checkpoint


def make_openings(n_pairs, rng, plies=2):
    ops = []
    cells = rng.permutation(np.tile(np.arange(49), n_pairs // 49 + 1))[:n_pairs]
    for first in cells:
        seq = [int(first)]
        board = np.zeros((7, 7), dtype=np.int8)
        board[first // 7, first % 7] = 1
        player, lm = 2, (int(first) // 7, int(first) % 7)
        for _ in range(plies - 1):
            legal = np.flatnonzero(legal_mask(board, player, lm))
            mv = int(rng.choice(legal))
            seq.append(mv)
            board[mv // 7, mv % 7] = player
            player, lm = 3 - player, (mv // 7, mv % 7)
        ops.append(seq)
    return ops


class ArenaGame:
    def __init__(self, opening, x_is_a, start=None):
        """start : position de départ (plateau, joueur au trait, dernier coup), sinon plateau vide."""
        self.board = np.zeros((7, 7), dtype=np.int8) if start is None else start[0].copy()
        self.player, self.lm = (1, None) if start is None else (start[1], start[2])
        self.x_is_a = x_is_a
        self.winner = None
        self.done = False
        self.moves = []
        for mv in opening:
            self.play(mv)
        self.root = None

    def play(self, mv):
        r, c = divmod(mv, 7)
        self.board[r, c] = self.player
        self.moves.append(mv)
        if is_win(self.board, r, c):
            self.winner, self.done = self.player, True
            return
        self.lm = (r, c)
        self.player = 3 - self.player
        if not (self.board == 0).any() or not legal_mask(self.board, self.player, self.lm).any():
            self.winner, self.done = 0, True

    def mover_is_a(self):
        return (self.player == 1) == self.x_is_a


def play_match(ev_a, ev_b, n_games, sims, oracle, rng, log=None, starts=None):
    """Retourne le bilan du point de vue de A. starts : positions de départ imposées
    (balanced.starts), chacune jouée dans les deux sens ; sinon ouvertures au hasard."""
    games = []
    if starts is not None:
        for st in starts:
            games += [ArenaGame([], True, st), ArenaGame([], False, st)]
    else:
        for op in make_openings(max(1, n_games // 2), rng):
            games += [ArenaGame(op, True), ArenaGame(op, False)]

    def settle(g):
        if g.root.terminal:
            v = g.root.value
            g.winner = g.player if v > 0.5 else (3 - g.player if v < -0.5 else 0)
            g.done = True

    for g in games:
        if not g.done:
            g.root = make_root(g.board, g.player, g.lm, oracle, use_oracle=True)
            settle(g)
    while True:
        active = [g for g in games if not g.done]
        if not active:
            break
        roots = [g.root for g in active]
        evs = [ev_a if g.mover_is_a() else ev_b for g in active]
        run_search(roots, sims, evs, oracle)
        for g in active:
            mv = choose(g.root, 0.0, rng)
            g.play(mv)
            if g.done:
                continue
            # l'arbre de l'autre camp n'est pas celui-ci : nouvelle racine fraîche
            g.root = make_root(g.board, g.player, g.lm, oracle, use_oracle=True)
            settle(g)
    w = d = l = 0
    w_x = w_o = l_x = l_o = 0
    for g in games:
        a_player = 1 if g.x_is_a else 2
        if g.winner == 0:
            d += 1
        elif g.winner == a_player:
            w += 1
            w_x += g.x_is_a; w_o += not g.x_is_a
        else:
            l += 1
            l_x += g.x_is_a; l_o += not g.x_is_a
    n = len(games)
    pts = [0.5 if g.winner == 0 else float(g.winner == (1 if g.x_is_a else 2)) for g in games]
    pairs = np.array(pts).reshape(-1, 2).mean(1)  # les deux parties d'une même ouverture
    return {"parties": n, "erreur_type": round(float(pairs.std() / np.sqrt(len(pairs))), 4),
            "paires_decisives": int((pairs != 0.5).sum()), "victoires": w, "nulles": d, "defaites": l,
            "score": round((w + 0.5 * d) / n, 4),
            "victoires_avec_X": w_x, "victoires_avec_O": w_o,
            "defaites_avec_X": l_x, "defaites_avec_O": l_o}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--games", type=int, default=200)
    ap.add_argument("--sims", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    ev_a = Evaluator(load_checkpoint(a.a, dev), dev)
    ev_b = Evaluator(load_checkpoint(a.b, dev), dev)
    t0 = time.time()
    res = play_match(ev_a, ev_b, a.games, a.sims, TablebaseOracle(DEFAULT_DB), np.random.default_rng(a.seed))
    res["secondes"] = round(time.time() - t0, 1)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
