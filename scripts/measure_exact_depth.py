#!/usr/bin/env python3
"""Mesure à partir de quel demi-coup le moteur prouve TOUTES les positions en direct.

Pour chaque demi-coup demandé, tire des positions au hasard (parties aléatoires
jouées avec les règles Python), puis demande au moteur (sans tablebase) un résultat
exact pour tous les coups, avec un budget de temps par position. Deux taux sont donnés :
« tous coups » = le moteur prouve la valeur de CHAQUE coup (ce qu'il faut pour dire
« ce coup-ci perd ») ; « résultat » = il prouve au moins qui gagne dans la position.

Le livre d'ouvertures doit couvrir les demi-coups où ce taux n'est pas de 100 %.

    python scripts/measure_exact_depth.py --plies 8 10 12 14 16 --samples 200 --time-ms 2000
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from prove_tree import DEFAULT_ENGINE, legal_moves, play, start_state  # noqa: E402


def random_position(ply: int, rng: random.Random):
    """Partie aléatoire de `ply` demi-coups, sans fin de partie en route (None si raté)."""
    st = start_state([])
    for _ in range(ply):
        moves = legal_moves(st)
        if not moves:
            return None
        rng.shuffle(moves)
        for mv in moves:
            child = play(st, mv)
            if not child.is_terminal:
                st = child
                break
        else:
            return None
    return st


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plies", type=int, nargs="+", default=[8, 10, 12, 14, 16, 18, 20])
    ap.add_argument("--samples", type=int, default=200)
    ap.add_argument("--time-ms", type=int, default=2000)
    ap.add_argument("--engine", default=str(DEFAULT_ENGINE))
    ap.add_argument("--tt-mb", type=int, default=1024)
    ap.add_argument("--seed", type=int, default=211)
    ap.add_argument("--prove-all", action="store_true",
                    help="demande au moteur de prouver chaque coup (option prove_all)")
    ap.add_argument("--out", default=None, help="fichier JSON de résultats")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    eng = subprocess.Popen(
        [args.engine, "--tt-mb", str(args.tt_mb)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
    )
    results = []
    print(f"{'demi-coup':>9} {'tous coups':>11} {'résultat':>10} {'gain/perte/nulle':>18} {'médiane ms':>11} {'max ms':>8}")
    for ply in args.plies:
        proven = 0
        pos_proven = 0
        verdicts = {"gain": 0, "perte": 0, "nulle": 0}
        times = []
        done = 0
        while done < args.samples:
            st = random_position(ply, rng)
            if st is None:
                continue
            done += 1
            req = {
                "board": st.board.astype(int).tolist(),
                "current_player": int(st.current_player),
                "last_move": list(st.last_move_position) if st.last_move_position else None,
                "depth": 60,
                "time_ms": args.time_ms,
                "exact": True,
                "all_moves": True,
                "prove_all": args.prove_all,
            }
            eng.stdin.write(json.dumps(req) + "\n")
            eng.stdin.flush()
            resp = json.loads(eng.stdout.readline())
            times.append(int(resp.get("elapsed_ms", 0)))
            moves = resp.get("moves", [])
            if resp.get("proven") in ("gain", "perte", "nulle"):
                pos_proven += 1
            all_exact = bool(moves) and all(m.get("proven") in ("gain", "perte", "nulle") for m in moves)
            if all_exact:
                proven += 1
                verdicts[resp.get("proven", "")] = verdicts.get(resp.get("proven", ""), 0) + 1
        row = {
            "ply": ply,
            "samples": done,
            "proven": proven,
            "position_proven": pos_proven,
            "verdicts": verdicts,
            "median_ms": statistics.median(times),
            "max_ms": max(times),
        }
        results.append(row)
        v = f"{verdicts['gain']}/{verdicts['perte']}/{verdicts['nulle']}"
        print(f"{ply:>9} {proven:>5}/{done:<5} {pos_proven:>4}/{done:<5} {v:>18} {row['median_ms']:>11.0f} {row['max_ms']:>8}", flush=True)
    eng.stdin.close()
    if args.out:
        Path(args.out).write_text(json.dumps(results, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
