"""
Auto-jeu contre des adversaires VARIÉS (en local) : anciennes générations de champions, ou
bots du site niveaux 4 à 6 (même code que le site, base en lecture seule, rien en ligne).

But : apprendre où un adversaire imparfait se trompe. Les parties vont jusqu'au bout (pas
d'arrêt sur une nulle prouvée), le résultat réel sert de cible de valeur. Sont écrites les
positions du cerveau (avec sa politique MCTS) ET celles de l'adversaire (politique à zéro :
seule la valeur est apprise, on n'imite pas ses coups). Même format que selfplay.py.

  python varied.py --ck run/prof/prof_159.pt --kind gens --games 64 --out X --tag varied_gens
  python varied.py --ck run/prof/prof_159.pt --kind site --games 64 --out X --tag varied_site
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch

from common import DEFAULT_DB, encode_planes
from mcts import Evaluator, TablebaseOracle, choose, make_root, run_search, visit_policy
from model import load_checkpoint
from selfplay import Game, games_to_arrays

CHAMPIONS = Path(__file__).resolve().parent / "run" / "champions"
NO_PI = np.zeros(49, dtype=np.float32)
_TL = threading.local()


def setup_site():
    """Un moteur Rust par fil, pour faire répondre les bots du site en parallèle."""
    import level6_match

    level6_match.load_level6()  # base en lecture seule + vérifie le moteur
    import api.services.bot_registry as br
    from api.services.engine_client import EngineClient

    clients = []

    def client():
        if not hasattr(_TL, "client"):
            _TL.client = EngineClient()
            clients.append(_TL.client)
        return _TL.client

    br.get_engine_client = client
    return br.BotRegistry, clients


def site_move(g, registry_cls, level):
    from game.game_engine import GameEngine

    if not hasattr(_TL, "reg"):
        _TL.reg = registry_cls()
    eng = GameEngine()
    eng.reset()
    for mv in g.moves:
        eng.step(divmod(mv, 7))
    m = _TL.reg.choose_move(level, eng)
    return None if m is None else int(m[0]) * 7 + int(m[1])


class VGame(Game):
    def __init__(self, rng, random_plies, me, opp):
        self.moves = []
        super().__init__(rng, random_plies)
        self.me, self.opp, self.mine = me, opp, 0

    def play_raw(self, mv):
        self.moves.append(int(mv))
        super().play_raw(mv)


def search(games, ev, oracle, sims, rng, noise):
    """Recherche sur la position de chaque partie ; racine jamais arrêtée par la base."""
    for g in games:
        g.root = make_root(g.board, g.player, g.lm, oracle, use_oracle=False)
    run_search([g.root for g in games], sims, [ev] * len(games), oracle, rng=rng, noise=noise)


def play_lot(ev, oracle, n, sims, rng, pick_opp, opp_moves, temp_plies=6):
    games = [VGame(rng, 1 + int(rng.integers(0, 3)), 1 + k % 2, pick_opp(k)) for k in range(n)]
    while True:
        active = [g for g in games if not g.done]
        if not active:
            return games
        mine = [g for g in active if g.player == g.me]
        theirs = [g for g in active if g.player != g.me]
        if mine:
            search(mine, ev, oracle, sims, rng, True)
            for g in mine:
                g.records.append((encode_planes(g.board, g.player, g.lm), visit_policy(g.root), g.player, g.ply,
                                  g.root.empty))
                g.mine += 1
                g.play_raw(choose(g.root, 1.0 if g.mine <= temp_plies else 0.0, rng))
                g.root = None
        if theirs:
            for g, mv in zip(theirs, opp_moves(theirs)):
                if mv is None:
                    raise RuntimeError("l'adversaire n'a pas rendu de coup")
                g.records.append((encode_planes(g.board, g.player, g.lm), NO_PI, g.player, g.ply,
                                  int((g.board == 0).sum())))
                g.play_raw(mv)
                g.root = None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ck", required=True)
    ap.add_argument("--kind", choices=["gens", "site"], required=True)
    ap.add_argument("--games", type=int, default=256)
    ap.add_argument("--batch", type=int, default=128)
    ap.add_argument("--sims", type=int, default=800)
    ap.add_argument("--opp-sims", type=int, default=200, help="simulations des anciennes générations")
    ap.add_argument("--fils", type=int, default=8, help="bots du site en parallèle")
    ap.add_argument("--out", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    torch.set_num_threads(1)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    ev = Evaluator(load_checkpoint(a.ck, dev), dev)
    oracle = TablebaseOracle(DEFAULT_DB, solver_leaf_max=10)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    clients = []
    if a.kind == "site":
        registry_cls, clients = setup_site()
        pool = ThreadPoolExecutor(a.fils)

        def opp_moves(gs):
            return list(pool.map(lambda g: site_move(g, registry_cls, g.opp), gs))
    else:
        plain = TablebaseOracle(None)
        gens = sorted(CHAMPIONS.glob("gen_*.pt"))
        cache = {}

        def opp_moves(gs):
            res = {}
            for name in {g.opp for g in gs}:
                if name not in cache:
                    cache[name] = Evaluator(load_checkpoint(str(CHAMPIONS / f"{name}.pt"), dev), dev)
                sub = [g for g in gs if g.opp == name]
                search(sub, cache[name], plain, a.opp_sims, rng, False)
                for g in sub:
                    res[id(g)] = choose(g.root, 1.0 if g.ply <= 8 else 0.0, rng)
            return [res[id(g)] for g in gs]

    done = part = 0
    while done < a.games:
        n = min(a.batch, a.games - done)
        path = out / f"{a.tag}_part{part:03d}.npz"
        rng = np.random.default_rng([a.seed, part])
        if not path.exists():
            t0 = time.time()
            if a.kind == "site":
                levels = ["level_4", "level_5", "level_6", "level_6"]
                pick = lambda k: levels[(k // 2) % 4]  # noqa: E731  (k // 2 : chaque niveau joue X et O)
            else:
                # 4 anciennes générations par lot, en évitant les toutes premières (trop faibles)
                old = [p.stem for p in gens if int(p.stem[4:]) >= 5]
                four = [old[i] for i in rng.permutation(len(old))[:4]]
                pick = lambda k: four[(k // 2) % len(four)]  # noqa: E731
            games = play_lot(ev, oracle, n, a.sims, rng, pick, opp_moves)
            arr = games_to_arrays(games)
            tmp = path.with_suffix(".tmp.npz")
            np.savez_compressed(tmp, **arr)
            tmp.replace(path)
            res = {}
            for g in games:
                r = res.setdefault(g.opp, {"X": [0, 0, 0], "O": [0, 0, 0]})["X" if g.me == 1 else "O"]
                r[1 if g.winner == 0 else (0 if g.winner == g.me else 2)] += 1
            print(json.dumps({"lot": part, "parties": n, "positions": len(arr["value"]), "V/N/D": res,
                              "secondes": round(time.time() - t0, 1)}), flush=True)
        done += n
        part += 1
    for c in clients:
        c.close()


if __name__ == "__main__":
    main()
