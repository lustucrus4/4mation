"""
Étiquettes EXACTES pour l'auto-jeu : pour les positions de milieu de partie avec
peu de cases vides (par défaut 11 à 18), calcule la valeur exacte avec le solveur
(endgame.py, plafond de nœuds par position) et l'écrit à côté du fichier :
  run/selfplay/iter_XXX/w0_part000.exact.npy  (int8 : 0 gain, 1 nulle, 2 perte, -1 inconnu)
trainer.py remplace alors le résultat de la partie par cette valeur exacte.

Tourne en continu (fichiers les plus récents d'abord). Un seul cœur par processus.
  python label_exact.py --root run --shard 0 --shards 2
"""

from __future__ import annotations

import argparse
import time
import zlib
from pathlib import Path

import numpy as np

from endgame import Budget, EndgameSolver

CLASS = {1: 0, 0: 1, -1: 2}


def label_file(f: Path, lo, hi, max_nodes, solver):
    d = np.load(f)
    x, empty = d["x"], d["empty"]
    out = np.full(len(empty), -1, dtype=np.int8)
    done = gave_up = 0
    for i in np.flatnonzero((empty >= lo) & (empty <= hi)):
        solver.nodes = 0
        try:
            v, _ = solver.solve_planes(x[i])
            out[i] = CLASS[v]
            done += 1
        except Budget:
            gave_up += 1
    tmp = f.with_name(f.stem + ".exact.tmp.npy")
    np.save(tmp, out)
    tmp.replace(f.with_name(f.stem + ".exact.npy"))
    return done, gave_up


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="run")
    ap.add_argument("--lo", type=int, default=11)
    ap.add_argument("--hi", type=int, default=18)
    ap.add_argument("--max-nodes", type=int, default=2_000_000)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--shards", type=int, default=1)
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    root = Path(a.root) / "selfplay"
    while True:
        files = sorted((f for f in root.glob("iter_*/*.npz") if ".tmp" not in f.name),
                       key=lambda p: p.stat().st_mtime, reverse=True)
        todo = [f for f in files if not f.with_name(f.stem + ".exact.npy").exists()
                and zlib.crc32((f.parent.name + f.name).encode()) % a.shards == a.shard]
        if not todo:
            if a.once:
                return
            time.sleep(60)
            continue
        f = todo[0]
        solver = EndgameSolver(cache_size=1_000_000, max_nodes=a.max_nodes)
        t = time.time()
        done, gave = label_file(f, a.lo, a.hi, a.max_nodes, solver)
        print(f"{f.parent.name}/{f.name} : {done} exactes, {gave} abandonnées, {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
