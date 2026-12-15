"""Test de charge du niveau Extrême, dans les conditions du serveur.

Le serveur sert l'API avec gunicorn : WORKERS processus (8), chacun traitant une requête à la
fois, et BRAIN_THREADS=1 (une partie occupe un cœur au plus). On reproduit ce schéma avec un
pool de WORKERS processus, et PARTIES joueurs simultanés qui demandent chacun un coup à
Extrême dès que c'est son tour (pire cas : réponse humaine instantanée, ici un coup du
niveau 3). Le temps mesuré par coup comprend l'attente d'un processus libre.

  .venv\\Scripts\\python.exe scripts/load_test_brain.py --parties 10 --workers 8
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "script")]
os.environ["BRAIN_THREADS"] = "1"
os.environ.setdefault("BRAIN_TABLEBASE", str(ROOT / "script" / "solver" / "data" / "tablebase_regle_nulle.db"))

_reg = None


def _move(bot_id: str, history):
    """Une « requête » : rejoue la partie puis demande un coup (comme /api/ai_move)."""
    global _reg
    from game.game_engine import GameEngine

    if _reg is None:
        from api.services.bot_registry import BotRegistry

        _reg = BotRegistry()
    eng = GameEngine()
    eng.reset()
    for r, c in history:
        eng.step((r, c))
    t0 = time.perf_counter()
    m = _reg.choose_move(bot_id, eng)
    return (int(m[0]), int(m[1])), time.perf_counter() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parties", type=int, default=10)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--bot", default="brain_5")
    ap.add_argument("--adversaire", default="level_3")
    args = ap.parse_args()

    lat, calc = [], []
    lock = threading.Lock()
    with ProcessPoolExecutor(args.workers) as pool:
        # échauffement : charge le cerveau dans chaque processus
        list(pool.map(_move, [args.bot] * args.workers, [[]] * args.workers))

        def player(i):
            from game.game_engine import GameEngine

            eng = GameEngine()
            eng.reset()
            hist = []
            brain_x = i % 2 == 0
            while not eng.is_terminal():
                x_turn = eng.get_state().current_player == 1
                bot = args.bot if x_turn == brain_x else args.adversaire
                t0 = time.perf_counter()
                m, dt = pool.submit(_move, bot, list(hist)).result()
                if bot == args.bot:
                    with lock:
                        lat.append(time.perf_counter() - t0)
                        calc.append(dt)
                eng.step(m)
                hist.append(m)

        t0 = time.perf_counter()
        ths = [threading.Thread(target=player, args=(i,)) for i in range(args.parties)]
        for t in ths:
            t.start()
        for t in ths:
            t.join()
    lat.sort()
    print(f"{args.parties} parties simultanées, {args.workers} processus, {len(lat)} coups d'Extrême "
          f"en {time.perf_counter() - t0:.0f} s")
    print(f"temps par coup (attente comprise) : moyenne {statistics.mean(lat):.2f} s, "
          f"médiane {statistics.median(lat):.2f} s, 95e centile {lat[int(0.95 * len(lat))]:.2f} s, "
          f"max {lat[-1]:.2f} s ; coups > 2 s : {sum(x > 2 for x in lat)}")
    print(f"calcul seul : moyenne {statistics.mean(calc):.2f} s, max {max(calc):.2f} s")


if __name__ == "__main__":
    main()
