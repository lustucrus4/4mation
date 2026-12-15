"""
Calibrage des niveaux « cerveau » du site : matchs contre les 6 niveaux actuels et entre eux.

Chaque ouverture (premier coup tiré au hasard) est jouée deux fois, couleurs inversées.
Score du point de vue du premier joueur nommé (gain 1, nul 0,5).

  ..\\..\\.venv\\Scripts\\python.exe levels_calib.py --games 24 --procs 6 --out run/results/levels_calib.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "script")]
os.environ.setdefault("BRAIN_THREADS", "1")
os.environ.setdefault("BRAIN_TABLEBASE", str(ROOT / "script" / "solver" / "data" / "tablebase_regle_nulle.db"))

# Candidats (paramètres de api.services.brain_bot.BrainBot)
CONFIGS = {
    "C0": dict(sims=0, temperature=1.0, random_rate=0.6, use_books=False, use_tablebase=False, solve_max=0),
    "C1": dict(sims=0, temperature=1.0, random_rate=0.25, use_books=False, use_tablebase=False, solve_max=0),
    "C2": dict(sims=0, temperature=0.5, random_rate=0.05, use_books=False, use_tablebase=False, solve_max=0),
    "C3": dict(sims=0, temperature=0.0, random_rate=0.0, use_books=False, use_tablebase=False, solve_max=10),
    "C4": dict(sims=64, use_books=False, use_tablebase=True, solve_max=12),
    "C5": dict(sims=400, use_books=True, use_tablebase=True, solve_max=16),
    "X7": {},  # Extrême (réglage du site)
}

PAIRS = [
    ("C1", "level_1"), ("C1", "level_2"), ("C1", "level_3"),
    ("C2", "level_2"), ("C2", "level_3"), ("C2", "level_4"),
    ("C3", "level_3"), ("C3", "level_4"), ("C3", "level_5"),
    ("C4", "level_4"), ("C4", "level_5"), ("C4", "level_6"),
    ("C5", "level_5"), ("C5", "level_6"),
    ("C2", "C1"), ("C3", "C2"), ("C4", "C3"), ("C5", "C4"), ("X7", "C5"),
]

_reg = None
_brains: dict = {}


def _player(name):
    global _reg
    if name in CONFIGS:
        if name not in _brains:
            from api.services.brain_bot import BrainBot

            _brains[name] = BrainBot(**CONFIGS[name])
        return _brains[name].choose_move
    if _reg is None:
        from api.services.bot_registry import BotRegistry

        _reg = BotRegistry()
    return lambda eng: _reg.choose_move(name, eng)


def play(job):
    a, b, first, a_is_x, seed = job
    import random

    from game.game_engine import GameEngine

    random.seed(seed)
    eng = GameEngine()
    eng.reset()
    eng.step(first)
    pa, pb = _player(a), _player(b)
    t = {a: 0.0, b: 0.0}
    n = {a: 0, b: 0}
    while not eng.is_terminal():
        x_to_move = eng.get_state().current_player == 1
        who = a if x_to_move == a_is_x else b
        t0 = time.perf_counter()
        m = (pa if who == a else pb)(eng)
        t[who] += time.perf_counter() - t0
        n[who] += 1
        eng.step(m)
    w = eng.get_winner()
    w = int(w) if w is not None else 0
    a_color = 1 if a_is_x else 2
    score = 1.0 if w == a_color else (0.0 if w in (1, 2) else 0.5)
    return a, b, score, a_is_x, t[a] / max(1, n[a]), t[b] / max(1, n[b])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=24)
    ap.add_argument("--procs", type=int, default=6)
    ap.add_argument("--pairs", default="", help="ex. C1:level_2,C3:level_4 (défaut : toutes)")
    ap.add_argument("--out", default="run/results/levels_calib.json")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    import random

    rng = random.Random(args.seed)
    pairs = [tuple(p.split(":")) for p in args.pairs.split(",")] if args.pairs else PAIRS
    jobs = []
    for a, b in pairs:
        for g in range(args.games // 2):
            first = (rng.randrange(7), rng.randrange(7))
            for a_is_x in (True, False):
                jobs.append((a, b, first, a_is_x, rng.randrange(1 << 30)))
    res: dict = {}
    t0 = time.time()
    with Pool(args.procs) as pool:
        for i, (a, b, s, ax, ta, tb) in enumerate(pool.imap_unordered(play, jobs), 1):
            r = res.setdefault(f"{a} vs {b}", {"n": 0, "score": 0.0, "v": 0, "nul": 0, "d": 0, "ta": 0.0, "tb": 0.0})
            r["n"] += 1
            r["score"] += s
            r["v" if s == 1 else ("nul" if s == 0.5 else "d")] += 1
            r["ta"] += ta
            r["tb"] += tb
            if i % 20 == 0 or i == len(jobs):
                print(f"{i}/{len(jobs)} parties, {time.time() - t0:.0f} s", flush=True)
    out = {}
    for k, r in res.items():
        out[k] = {"parties": r["n"], "score": round(r["score"] / r["n"], 3), "V/N/D": f"{r['v']}/{r['nul']}/{r['d']}",
                  "s_par_coup": [round(r["ta"] / r["n"], 3), round(r["tb"] / r["n"], 3)]}
        print(f"{k:22s} {out[k]['score']:.3f}  {out[k]['V/N/D']:>9s}  {out[k]['s_par_coup']}")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps({"configs": CONFIGS, "resultats": out}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
