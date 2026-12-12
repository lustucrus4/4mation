"""
Mesure du bot au budget de temps (1 s visée, 2 s max, réseau sur CPU) : temps de
réflexion par coup et force, en série contre le même cerveau à 400 simulations par coup
(réseau sur la carte graphique). Les deux joueurs ont les mêmes aides (preuves, non-perte,
fin exacte).

  python time_test.py --ck run/champions/gen_016.pt --games 100
"""

from __future__ import annotations

import argparse
import json
import time

import numpy as np
import torch

from common import DEFAULT_DB, is_win, legal_mask
from mcts import Evaluator, TablebaseOracle
from model import load_checkpoint
from player import BrainPlayer
from proofs import NonLossBook, ProofBook


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ck", default="run/champions/gen_016.pt")
    ap.add_argument("--games", type=int, default=100)
    ap.add_argument("--time", type=float, default=1.0)
    ap.add_argument("--time-max", type=float, default=2.0)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", default="run/results/time_test.json")
    ap.add_argument("--onnx", action="store_true", help="bot testé : réseau ONNX (fast.py)")
    ap.add_argument("--opp-ck", default=None, help="cerveau adverse (par défaut le même)")
    ap.add_argument("--opp-onnx", action="store_true", help="adversaire au temps en ONNX")
    ap.add_argument("--opp", default="fixed400", help="fixed400 (400 simulations, GPU) ou time (même budget, PyTorch CPU)")
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    pb, nl = ProofBook(), NonLossBook()
    oracle = TablebaseOracle(DEFAULT_DB, solver_leaf_max=10, solver_root_max=14)
    if a.onnx:
        from fast import OnnxEvaluator, export_onnx
        from pathlib import Path

        op = Path(a.ck).with_suffix(".onnx")
        if not op.exists():
            export_onnx(a.ck, op)
        ev_t = OnnxEvaluator(op, a.threads)
    else:
        ev_t = Evaluator(load_checkpoint(a.ck, "cpu"), "cpu")
    timed = BrainPlayer(ev_t, oracle, solve_max=16, proofbook=pb,
                        nonloss=nl, time_target=a.time, time_max=a.time_max)
    gdev = "cuda" if torch.cuda.is_available() else "cpu"
    if a.opp == "time":
        ock = a.opp_ck or a.ck
        if a.opp_onnx:
            from fast import OnnxEvaluator, export_onnx
            from pathlib import Path

            oop = Path(ock).with_suffix(".onnx")
            if not oop.exists():
                export_onnx(ock, oop)
            ev_o = OnnxEvaluator(oop, a.threads)
        else:
            ev_o = Evaluator(load_checkpoint(ock, "cpu"), "cpu")
        fixed = BrainPlayer(ev_o, oracle, solve_max=16, proofbook=pb,
                            nonloss=nl, time_target=a.time, time_max=a.time_max)
    else:
        fixed = BrainPlayer(Evaluator(load_checkpoint(a.ck, gdev), gdev), oracle, sims=400, solve_max=16,
                            proofbook=pb, nonloss=nl)
    rng = np.random.default_rng(5)
    firsts = rng.permutation(np.tile(np.arange(49), 3))[: a.games // 2]
    times, search_times, sims = [], [], []
    res = {"victoire": 0, "nulle": 0, "defaite": 0}
    t_all = time.time()
    for k, first in enumerate(firsts):
        for timed_is_x in (True, False):
            board = np.zeros((7, 7), dtype=np.int8)
            r, c = divmod(int(first), 7)
            board[r, c] = 1
            player, lm, winner = 2, (r, c), None
            while winner is None:
                me = (player == 1) == timed_is_x
                if me:
                    before = timed.stats["recherche"]
                    t = time.perf_counter()
                    mv = timed.move(board, player, lm, rng)
                    dt = time.perf_counter() - t
                    times.append(dt)
                    if timed.stats["recherche"] != before:
                        search_times.append(dt)
                        sims.append(timed.last.get("simulations", 0))
                else:
                    mv = fixed.move(board, player, lm, rng)
                r, c = divmod(int(mv), 7)
                board[r, c] = player
                if is_win(board, r, c):
                    winner = player
                    break
                lm = (r, c)
                player = 3 - player
                if not (board == 0).any() or not legal_mask(board, player, lm).any():
                    winner = 0
            tp = 1 if timed_is_x else 2
            res["nulle" if winner == 0 else ("victoire" if winner == tp else "defaite")] += 1
        n = 2 * (k + 1)
        summary = {"parties": n, "bot_au_temps": res, "score": round((res["victoire"] + 0.5 * res["nulle"]) / n, 4),
                   "coups": len(times), "temps_moyen_s": round(float(np.mean(times)), 3),
                   "temps_max_s": round(float(np.max(times)), 3),
                   "coups_recherche": len(search_times),
                   "temps_moyen_recherche_s": round(float(np.mean(search_times)), 3) if search_times else None,
                   "simulations_moyennes": round(float(np.mean(sims))) if sims else None,
                   "simulations_min": int(np.min(sims)) if sims else None,
                   "plus_de_2s": int(sum(t > 2.0 for t in times)), "minutes": round((time.time() - t_all) / 60, 1),
                   "sources": timed.stats}
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=1, ensure_ascii=False)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
