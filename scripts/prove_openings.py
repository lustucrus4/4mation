#!/usr/bin/env python3
"""Cherche le résultat prouvé de chaque premier coup, en parallèle sur tous les cœurs.

Le moteur Rust est mono-thread : pour profiter d'une machine à 16 cœurs, ce script
découpe chaque ouverture en sous-problèmes indépendants (une position par réponse du
second joueur), lance un moteur par sous-problème, et combine les résultats :

- si TOUTES les réponses du second joueur perdent, le premier coup gagne : le script
  construit alors l'arbre de preuve complet (``prove_tree.py build``) et le revérifie
  sans moteur (``prove_tree.py verify``). Seul ce cas est annoncé « prouvé » ;
- si une réponse gagne pour le second joueur, le premier coup perd (annoncé comme
  tel par le moteur, mais sans certificat : à confirmer par un arbre de preuve dont
  l'attaquant est le second joueur, ``prove_tree.py build --opening "r,c r2,c2"``) ;
- sinon, l'ouverture reste « pas encore prouvée », avec la liste des réponses à creuser.

Les résultats sont écrits au fur et à mesure dans un fichier JSON, et un sous-problème
déjà résolu n'est pas recalculé si on relance le script (reprise après coupure).

    python scripts/prove_openings.py --workers 15 --time-min 60
    python scripts/prove_openings.py --openings "2,2 1,3" --workers 8 --time-min 240
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from prove_tree import DEFAULT_ENGINE, legal_moves, play, start_state  # noqa: E402

# Un représentant par classe de symétrie du premier coup (les 10 orbites du 7×7).
ALL_OPENINGS = [(3, 3), (2, 3), (2, 2), (1, 3), (1, 2), (1, 1), (0, 3), (0, 2), (0, 1), (0, 0)]
PROOF_DIR = ROOT / "script" / "solver" / "proofs"


def engine_path(raw: str) -> str:
    p = Path(raw)
    if os.name == "nt" and p.suffix == "":
        p = p.with_suffix(".exe")
    return str(p)


def solve_position(engine: str, opening: List[Tuple[int, int]], time_ms: int, tt_mb: int) -> Dict:
    """Résultat moteur pour la position après `opening` (joueur au trait)."""
    st = start_state(opening)
    req = {
        "board": st.board.astype(int).tolist(),
        "current_player": int(st.current_player),
        "last_move": list(st.last_move_position),
        "depth": 80,
        "time_ms": time_ms,
        "exact": False,
        "all_moves": True,
    }
    proc = subprocess.run(
        [engine, "--tt-mb", str(tt_mb)],
        input=json.dumps(req) + "\n",
        capture_output=True,
        text=True,
    )
    resp = json.loads(proc.stdout.strip().splitlines()[0])
    return {
        "proven": resp.get("proven"),  # du point de vue du joueur au trait
        "mate_in": resp.get("mate_in"),
        "depth": resp.get("depth"),
        "elapsed_ms": resp.get("elapsed_ms"),
        "best_move": resp.get("best_move"),
    }


def fmt(mv: Tuple[int, int]) -> str:
    return f"{mv[0]},{mv[1]}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--openings", default=None, help='ex. "2,2 1,3" (défaut : les 10 orbites)')
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--time-min", type=float, default=60.0, help="budget par sous-problème, en minutes")
    ap.add_argument("--tt-mb", type=int, default=1024, help="mémoire par moteur (× workers au total)")
    ap.add_argument("--engine", default=str(DEFAULT_ENGINE))
    ap.add_argument("--state", default=str(PROOF_DIR / "openings_state.json"))
    args = ap.parse_args()

    engine = engine_path(args.engine)
    openings = (
        [tuple(int(x) for x in part.split(",")) for part in args.openings.split()]
        if args.openings
        else ALL_OPENINGS
    )
    state_path = Path(args.state)
    state: Dict[str, Dict] = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    time_ms = int(args.time_min * 60_000)

    # Sous-problèmes : position après (premier coup, réponse) — c'est au premier joueur.
    jobs = []
    for first in openings:
        root = start_state([first])
        for reply in legal_moves(root):
            key = f"{fmt(first)} {fmt(reply)}"
            done = state.get(key)
            if done and done.get("proven") in ("gain", "perte", "nulle"):
                continue
            if done and done.get("budget_ms", 0) >= time_ms:
                continue  # déjà tenté avec au moins ce budget
            jobs.append((first, reply, key))

    print(f"{len(jobs)} sous-problèmes, {args.workers} en parallèle, {args.time_min:g} min chacun "
          f"(≈ {len(jobs) * args.time_min / max(1, args.workers) / 60:.1f} h au pire)", flush=True)

    def run(job):
        first, reply, key = job
        res = solve_position(engine, [first, reply], time_ms, args.tt_mb)
        res["budget_ms"] = time_ms
        return key, res

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(run, j) for j in jobs]
        for fut in as_completed(futures):
            key, res = fut.result()
            state[key] = res
            state_path.write_text(json.dumps(state, indent=1, sort_keys=True), encoding="utf-8")
            print(f"  {key:<9} -> {res['proven']:<14} mat {res['mate_in']}  prof. {res['depth']}  "
                  f"{res['elapsed_ms'] / 1000:.0f} s", flush=True)

    # Bilan par ouverture.
    print("\nBilan (du point de vue du premier joueur) :")
    summary = {}
    for first in openings:
        replies = legal_moves(start_state([first]))
        res = {fmt(r): state.get(f"{fmt(first)} {fmt(r)}", {}).get("proven") for r in replies}
        if all(v == "gain" for v in res.values()):
            verdict = "gain (à certifier)"
        elif any(v == "perte" for v in res.values()):
            verdict = "perte selon le moteur (à certifier)"
        else:
            verdict = "pas encore prouvé"
        open_replies = [r for r, v in res.items() if v not in ("gain", "perte")]
        summary[fmt(first)] = verdict
        print(f"  {fmt(first)} : {verdict}" + (f" — à creuser : {' '.join(open_replies)}" if open_replies else ""))

        if verdict.startswith("gain"):
            out = PROOF_DIR / f"proof_{first[0]}{first[1]}.json.gz"
            if not out.exists():
                print(f"    construction du certificat -> {out.name}", flush=True)
                subprocess.run([sys.executable, str(ROOT / "scripts" / "prove_tree.py"), "build",
                                "--opening", fmt(first), "--out", str(out), "--engine", engine, "--depth", "80",
                                "--time-ms", str(time_ms)], check=False)
            r = subprocess.run([sys.executable, str(ROOT / "scripts" / "prove_tree.py"), "verify", str(out)],
                               capture_output=True, text=True)
            print("    " + r.stdout.strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
