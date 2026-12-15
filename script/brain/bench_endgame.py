"""
Banc d'essai du solveur exact de fin de partie (endgame.py), un seul cœur.

1. Exactitude : compare au résultat de la tablebase (lecture seule) sur des positions
   de la base, couche par couche ; et vérifie que le meilleur coup garde la valeur.
2. Temps : positions d'auto-jeu (run/selfplay) par nombre de cases vides, cache vidé
   avant chaque position (pire cas réaliste), moyenne et maximum.

  python bench_endgame.py --db-per-layer 100 --max-empty 10
"""

from __future__ import annotations

import argparse
import glob
import json
import random
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from common import DEFAULT_DB, board_from_blob, open_ro
from endgame import EndgameSolver

HERE = Path(__file__).resolve().parent
VAL = {"W": 1, "D": 0, "L": -1}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db-per-layer", type=int, default=100)
    ap.add_argument("--max-empty", type=int, default=10)
    ap.add_argument("--sp-per-layer", type=int, default=40)
    ap.add_argument("--time-cap", type=float, default=120.0, help="arrêt d'une couche si une position dépasse ce temps (s)")
    a = ap.parse_args()
    rep = {"exactitude_base": {}, "temps_autojeu": {}}
    conn = open_ro(DEFAULT_DB)
    rng = random.Random(0)

    # 1) exactitude contre la base
    for layer in range(1, min(a.max_empty, 12) + 1):  # la base s'arrête à 12 cases vides
        ok = tot = mv_ok = 0
        t_sum = 0.0
        while tot < a.db_per_layer:
            start = f"{rng.getrandbits(64):016x}"
            rows = conn.execute(
                "SELECT result,current_player,pos_last_move_row,pos_last_move_col,board_blob FROM positions "
                "WHERE empty_cells=? AND hash>? ORDER BY hash LIMIT 1", (layer, start)).fetchall()
            for res, pl, lr, lc, blob in rows:
                s = EndgameSolver()
                t = time.perf_counter()
                v, mv = s.solve_board(board_from_blob(blob), int(pl), (int(lr), int(lc)))
                t_sum += time.perf_counter() - t
                tot += 1
                ok += int(v == VAL[res])
                # le coup rendu garde-t-il la valeur ? (re-résolu après le coup)
                if mv >= 0:
                    b = board_from_blob(blob)
                    b[mv // 7, mv % 7] = pl
                    from common import is_win
                    if is_win(b, mv // 7, mv % 7):
                        mv_ok += int(v == 1)
                    elif not (b == 0).any():
                        mv_ok += int(v == 0)
                    else:
                        vc, _ = s.solve_board(b, 3 - int(pl), (mv // 7, mv % 7))
                        mv_ok += int(-vc == v)
                else:
                    mv_ok += int(v == 0)
        rep["exactitude_base"][layer] = {"n": tot, "accord": ok, "coup_garde_valeur": mv_ok,
                                         "temps_moyen_ms": round(1000 * t_sum / tot, 1)}
        print(f"base couche {layer:2d} : accord {ok}/{tot}, coup juste {mv_ok}/{tot}, {1000 * t_sum / tot:.1f} ms", flush=True)

    # 2) temps sur des positions d'auto-jeu
    files = glob.glob(str(HERE / "run" / "selfplay" / "iter_*" / "*.npz"))
    by_e = defaultdict(list)
    for f in files:
        d = np.load(f)
        for x, e in zip(d["x"], d["empty"]):
            if 1 <= e <= a.max_empty:
                by_e[int(e)].append(x)
    for e in sorted(by_e):
        xs = by_e[e]
        random.Random(e).shuffle(xs)
        times = []
        for x in xs[: a.sp_per_layer]:
            s = EndgameSolver()
            t = time.perf_counter()
            s.solve_planes(x)
            times.append(time.perf_counter() - t)
            if times[-1] > a.time_cap:
                break
        rep["temps_autojeu"][e] = {"n": len(times), "moyen_ms": round(1000 * float(np.mean(times)), 1),
                                   "median_ms": round(1000 * float(np.median(times)), 1),
                                   "max_ms": round(1000 * max(times), 1)}
        print(f"auto-jeu {e:2d} vides : n={len(times)} moyen {1000 * np.mean(times):.1f} ms, "
              f"médian {1000 * np.median(times):.1f} ms, max {1000 * max(times):.1f} ms", flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "bench_endgame.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
