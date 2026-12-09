"""
Match du cerveau contre le bot niveau 6 « Impossible » du site, lancé EN LOCAL
(moteur Rust 4mation-engine + tablebase.db d'origine, ouverte en lecture seule).
Aucun appel au site en production.

Ouvertures variées : le 1er coup est tiré parmi les 49 cases (imposé aux deux), puis
chacun joue. Chaque ouverture est jouée deux fois : le cerveau prend X puis O.

  python level6_match.py --ck champions/gen_005.pt --games 100 --sims 400 --out results/level6_gen_005.json
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import torch

from common import DEFAULT_DB, SCRIPT_DIR, is_win, legal_mask
from mcts import Evaluator, TablebaseOracle, choose, make_root, run_search
from model import load_checkpoint

REPO = SCRIPT_DIR.parent
if str(REPO) not in sys.path:
    sys.path.append(str(REPO))


def _ro_connect(path):
    p = Path(path).resolve().as_posix()
    conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute("PRAGMA query_only=1")
    return conn


def load_level6():
    # La consultation de la base du site appelle init_db()/connect() en écriture :
    # on les remplace AVANT tout usage par une ouverture en lecture seule.
    import api.services.tablebase_lookup as tl

    tl.init_db = lambda *_a, **_k: None
    tl.connect = _ro_connect
    from api.services.bot_registry import BotRegistry
    from api.services.engine_client import get_engine_client

    if not get_engine_client().is_available():
        raise SystemExit("Moteur Rust 4mation-engine introuvable : compiler script/solver_rust d'abord.")
    return BotRegistry()


# Premiers coups dont la valeur est prouvée (certificats de feat/preuve-centre) :
# X gagne en commençant au centre, en (2,3), (2,2), (1,2), (1,3) et leurs symétriques ;
# tous les autres premiers coups sont des nulles prouvées.
def _sym_cells(r, c):
    out = set()
    for rr, cc in ((r, c), (c, r)):
        for a, b in ((rr, cc), (6 - rr, cc), (rr, 6 - cc), (6 - rr, 6 - cc)):
            out.add(a * 7 + b)
    return out


GAIN_X = set().union(*(_sym_cells(r, c) for r, c in ((3, 3), (2, 3), (2, 2), (1, 2), (1, 3))))


def split_o(games):
    """Parties du cerveau avec O, séparées selon la valeur prouvée de l'ouverture."""
    out = {}
    for side, name, cond in (("O", "O_ouvertures_nulles", lambda f: f not in GAIN_X),
                             ("O", "O_ouvertures_gagnantes_X", lambda f: f in GAIN_X),
                             ("X", "X_ouvertures_gagnantes_X", lambda f: f in GAIN_X),
                             ("X", "X_ouvertures_nulles", lambda f: f not in GAIN_X)):
        g = [x for x in games if x["cerveau"] == side and cond(x["premier_coup"])]
        out[name] = {r: sum(x["resultat"] == r for x in g) for r in ("victoire", "nulle", "defaite")}
    # fautes de théorie : gain prouvé non converti, ou défaite là où la nulle était prouvée
    xg, xn, on = out["X_ouvertures_gagnantes_X"], out["X_ouvertures_nulles"], out["O_ouvertures_nulles"]
    out["fautes_theorie"] = xg["nulle"] + xg["defaite"] + xn["defaite"] + on["defaite"]
    # exploitation des erreurs du niveau 6 (là où un adversaire parfait tiendrait) :
    # points pris avec X sur les ouvertures nulles et avec O sur les ouvertures gagnantes pour X
    og = out["O_ouvertures_gagnantes_X"]
    n = sum(xn.values()) + sum(og.values())
    pts = xn["victoire"] + og["victoire"] + 0.5 * og["nulle"]
    out["score_exploitation"] = round(pts / n, 4) if n else None
    return out


def play_one(registry, brain, first, brain_is_x, rng):
    from game.game_engine import GameEngine

    eng = GameEngine()
    eng.reset()
    board = np.zeros((7, 7), dtype=np.int8)
    player, lm = 1, None
    moves = []

    def apply(mv):
        nonlocal player, lm
        r, c = divmod(mv, 7)
        _, ok, _ = eng.step((r, c))
        if not ok:
            raise RuntimeError(f"coup refusé par GameEngine : {(r, c)}")
        board[r, c] = player
        moves.append(mv)
        if is_win(board, r, c):
            return player
        lm = (r, c)
        player = 3 - player
        if not (board == 0).any() or not legal_mask(board, player, lm).any():
            return 0  # règle : pas de coup légal = nulle
        return None

    winner = apply(int(first))
    while winner is None:
        brain_turn = (player == 1) == brain_is_x
        if brain_turn:
            mv = brain.move(board, player, lm, rng)
        else:
            m = registry.choose_move("level_6", eng)
            if m is None:
                winner = 0
                break
            mv = int(m[0]) * 7 + int(m[1])
        winner = apply(mv)
    brain_player = 1 if brain_is_x else 2
    outcome = "nulle" if winner == 0 else ("victoire" if winner == brain_player else "defaite")
    return {"premier_coup": int(first), "cerveau": "X" if brain_is_x else "O", "resultat": outcome,
            "coups": len(moves), "partie": moves}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ck", required=True)
    ap.add_argument("--games", type=int, default=100)
    ap.add_argument("--sims", type=int, default=400)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--solver-leaf", type=int, default=0)
    ap.add_argument("--solver-root", type=int, default=0)
    ap.add_argument("--solve-max", type=int, default=0, help="jouer la fin exacte dès N cases vides (0 = non)")
    ap.add_argument("--proofs", action="store_true", help="suivre les certificats de preuve des ouvertures")
    ap.add_argument("--time", type=float, default=0.0, help="temps visé par coup en secondes (0 = --sims fixe)")
    ap.add_argument("--time-max", type=float, default=0.0, help="temps maximum par coup")
    ap.add_argument("--device", default="auto", help="auto, cuda ou cpu")
    ap.add_argument("--threads", type=int, default=4, help="fils de calcul sur CPU")
    a = ap.parse_args()
    dev = a.device if a.device != "auto" else ("cuda" if torch.cuda.is_available() else "cpu")
    if dev == "cpu":
        torch.set_num_threads(a.threads)
    ev = Evaluator(load_checkpoint(a.ck, dev), dev)
    oracle = TablebaseOracle(DEFAULT_DB, solver_leaf_max=a.solver_leaf, solver_root_max=a.solver_root)
    registry = load_level6()
    from player import BrainPlayer

    pb = None
    if a.proofs:
        from proofs import ProofBook

        pb = ProofBook()
    nl = None
    if a.proofs:
        from proofs import NonLossBook

        nl = NonLossBook()
    brain = BrainPlayer(ev, oracle, sims=a.sims, solve_max=a.solve_max, proofbook=pb, nonloss=nl,
                        time_target=a.time, time_max=a.time_max)
    rng = np.random.default_rng(a.seed)
    firsts = rng.permutation(np.tile(np.arange(49), 3))[: max(1, a.games // 2)]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    games = []
    t0 = time.time()
    for k, first in enumerate(firsts):
        for brain_is_x in (True, False):
            games.append(play_one(registry, brain, first, brain_is_x, rng))
            summary = {"checkpoint": a.ck, "parties": len(games), "en_cours": True, "coups_cerveau": brain.stats,
                       "secondes": round(time.time() - t0)}
            for side in ("X", "O"):
                g = [x for x in games if x["cerveau"] == side]
                summary[f"cerveau_{side}"] = {r: sum(x["resultat"] == r for x in g)
                                              for r in ("victoire", "nulle", "defaite")}
            summary.update(split_o(games))
            summary["score_cerveau"] = round(
                sum(1 if x["resultat"] == "victoire" else 0.5 if x["resultat"] == "nulle" else 0 for x in games)
                / len(games), 4)
            out.write_text(json.dumps({**summary, "detail": games}, indent=1, ensure_ascii=False), encoding="utf-8")
    summary["en_cours"] = False
    out.write_text(json.dumps({**summary, "detail": games}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
