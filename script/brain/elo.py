"""
Classement de type Elo de toutes les générations du cerveau.

Chaque série oppose deux champions (play_match de arena.py : ouvertures variées, chacune
jouée avec les deux couleurs). Les résultats s'accumulent dans run/elo_matches.json et le
classement (Bradley-Terry, la génération 0 vaut 0) est recalculé sur tous les résultats.

  python elo.py --initial            séries de départ entre les champions existants
  python elo.py                      affiche le classement
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
RUN = HERE / "run"
MATCHES = RUN / "elo_matches.json"


def gen_of(ck) -> int:
    return int(re.findall(r"gen_(\d+)", str(ck))[0])


def load_matches():
    return json.loads(MATCHES.read_text(encoding="utf-8")) if MATCHES.exists() else []


def ratings(matches=None):
    """Elo par génération (moindres carrés logistiques sur les scores, gen 0 = 0 si présente)."""
    matches = load_matches() if matches is None else matches
    gens = sorted({m["a"] for m in matches} | {m["b"] for m in matches})
    if not gens:
        return {}
    ix = {g: i for i, g in enumerate(gens)}
    r = np.zeros(len(gens))
    games = np.zeros(len(gens))
    for m in matches:
        n = m["v"] + m["n"] + m["d"] + 1
        games[ix[m["a"]]] += n; games[ix[m["b"]]] += n
    for _ in range(5000):
        grad = np.zeros(len(gens))
        for m in matches:
            n = m["v"] + m["n"] + m["d"] + 1  # +1 nulle fictive : évite l'infini sur un 100-0
            s = (m["v"] + 0.5 * m["n"] + 0.5) / n
            ia, ib = ix[m["a"]], ix[m["b"]]
            e = 1 / (1 + 10 ** ((r[ib] - r[ia]) / 400))
            grad[ia] += n * (s - e)
            grad[ib] -= n * (s - e)
        r += 300 * grad / games
        r -= r[0]
        if np.abs(grad / games).max() < 1e-5:
            break
    return {g: round(float(r[ix[g]])) for g in gens}


def series(ck_a, ck_b, n_games=100, sims=200, dev=None, log=print):
    from arena import play_match
    from common import DEFAULT_DB
    from mcts import Evaluator, TablebaseOracle
    from model import load_checkpoint

    dev = dev or ("cuda" if torch.cuda.is_available() else "cpu")
    ev_a = Evaluator(load_checkpoint(str(ck_a), dev), dev)
    ev_b = Evaluator(load_checkpoint(str(ck_b), dev), dev)
    a, b = gen_of(ck_a), gen_of(ck_b)
    t = time.time()
    res = play_match(ev_a, ev_b, n_games, sims, TablebaseOracle(DEFAULT_DB, solver_leaf_max=10, solver_root_max=16),
                     np.random.default_rng(1000 * a + b))
    m = {"a": a, "b": b, "v": res["victoires"], "n": res["nulles"], "d": res["defaites"],
         "sims": sims, "quand": time.strftime("%Y-%m-%dT%H:%M:%S")}
    ms = load_matches()
    ms.append(m)
    MATCHES.write_text(json.dumps(ms, indent=1), encoding="utf-8")
    log(f"Elo : génération {a} contre {b} : {res['victoires']} V / {res['nulles']} N / {res['defaites']} D "
        f"({time.time() - t:.0f} s)")
    return m


def opponents_for(new_gen, champions_dir=RUN / "champions", fixed=(10, 12, 15)):
    """Adversaires d'un nouveau champion : le précédent et quelques repères fixes."""
    have = {gen_of(p) for p in champions_dir.glob("gen_*.pt")}
    opp = {new_gen - 1, *fixed}
    return [champions_dir / f"gen_{g:03d}.pt" for g in sorted(opp) if g in have and g != new_gen]


def table(rt=None):
    rt = ratings() if rt is None else rt
    return " ; ".join(f"g{g} {v}" for g, v in sorted(rt.items(), key=lambda kv: -kv[1]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--initial", action="store_true")
    ap.add_argument("--games", type=int, default=100)
    ap.add_argument("--sims", type=int, default=200)
    a = ap.parse_args()
    if a.initial:
        c = RUN / "champions"
        pairs = [(15, 14), (14, 13), (13, 12), (12, 11), (11, 10), (10, 7), (7, 5), (5, 0), (15, 12), (15, 10), (12, 10)]
        done = {(m["a"], m["b"]) for m in load_matches()}
        for x, y in pairs:
            if (x, y) not in done:
                series(c / f"gen_{x:03d}.pt", c / f"gen_{y:03d}.pt", a.games, a.sims)
    print("Classement Elo :", table())


if __name__ == "__main__":
    main()
