"""
Test de jeu « sans aide » : force propre du cerveau (réseau + recherche MCTS), SANS
livres de preuves, SANS solveur exact, SANS tablebase.

Jeu fixe de positions de milieu de partie (15 à 18 cases vides) à valeur PROUVÉE :
positions issues de parties jouées par le réseau (tirage selon sa politique, graine
fixe, hors boucle d'entraînement), puis chaque coup légal est résolu exactement
(endgame.py). Ne sont gardées que les positions gagnantes ou nulles pour le trait où
au moins un coup fait perdre cette valeur.

Mesure : % de positions où le coup choisi garde la valeur prouvée, séparé X / O et
gain / nulle (recherche MCTS, et politique seule).

  python eval_pure.py --build                 (une fois : data/eval_pure.npz)
  python eval_pure.py --ck run/champions/gen_015.pt [--sims 400]
"""

from __future__ import annotations

import argparse
import json
import time
from multiprocessing import Pool

import numpy as np
import torch

from common import DATA_DIR, encode_planes, is_win, legal_mask
from mcts import Evaluator, TablebaseOracle, make_root, run_search, visit_policy

PATH = DATA_DIR / "eval_pure.npz"
PER_CAT = 300  # positions par catégorie (X/O × gain/nulle)


# ----------------------------------------------------------------- construction
def _gen_positions(ck, n_games, seed, dev):
    from model import load_checkpoint

    ev = Evaluator(load_checkpoint(ck, dev), dev)
    rng = np.random.default_rng(seed)
    found = {}
    games = []
    for _ in range(n_games):
        b = np.zeros((7, 7), dtype=np.int8)
        f = int(rng.integers(49))
        b[f // 7, f % 7] = 1
        games.append([b, 2, (f // 7, f % 7)])
    while games:
        xs = np.stack([encode_planes(b, p, lm) for b, p, lm in games])
        _, logits, _ = ev(xs)
        nxt = []
        for (b, p, lm), lg in zip(games, logits):
            legal = legal_mask(b, p, lm).reshape(-1)
            z = np.where(legal, lg, -1e9)
            pr = np.exp(z - z.max()); pr /= pr.sum()
            m = int(rng.choice(49, p=pr))
            b = b.copy(); r, c = divmod(m, 7); b[r, c] = p
            if is_win(b, r, c):
                continue
            q = 3 - p
            if not (b == 0).any() or not legal_mask(b, q, (r, c)).any():
                continue
            e = int((b == 0).sum())
            if 15 <= e <= 18:
                found[(b.tobytes(), q, r * 7 + c)] = (b, q, (r, c))
            if e > 15:
                nxt.append([b, q, (r, c)])
        games = nxt
    return list(found.values())


def _solve_children(args):
    board, player, lm = args
    from endgame import Budget, EndgameSolver

    s = EndgameSolver(cache_size=1_000_000, max_nodes=3_000_000)
    legal = np.flatnonzero(legal_mask(board, player, lm).reshape(-1))
    vals = np.full(49, -9, dtype=np.int8)
    for m in legal.tolist():
        r, c = divmod(m, 7)
        b = board.copy(); b[r, c] = player
        if is_win(b, r, c):
            vals[m] = 1
            continue
        q = 3 - player
        if not (b == 0).any():
            vals[m] = 0
            continue
        s.nodes = 0
        try:
            v, _ = s.solve_board(b, q, (r, c))
        except Budget:
            return None
        vals[m] = -v
    return vals


def build(ck, n_games=6000, seed=777, procs=8):
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    t0 = time.time()
    cands = _gen_positions(ck, n_games, seed, dev)
    rng = np.random.default_rng(seed)
    rng.shuffle(cands)
    print(f"{len(cands)} positions candidates ({time.time() - t0:.0f} s)", flush=True)
    keep = {(1, 1): [], (1, 0): [], (2, 1): [], (2, 0): []}
    with Pool(procs) as pool:
        for (b, p, lm), vals in zip(cands, pool.imap(_solve_children, cands, chunksize=4)):
            if vals is None:
                continue
            legal = vals > -9
            best = int(vals[legal].max())
            if best < 0 or (vals[legal] == best).all():
                continue  # perdue, ou tous les coups se valent : rien à mesurer
            k = (p, best)
            if len(keep[k]) < PER_CAT:
                keep[k].append((b, p, lm, vals == best, best))
            if all(len(v) >= PER_CAT for v in keep.values()):
                break
    rows = [x for v in keep.values() for x in v]
    np.savez_compressed(PATH, board=np.stack([r[0].reshape(-1) for r in rows]),
                        player=np.array([r[1] for r in rows], dtype=np.int8),
                        lm=np.array([r[2][0] * 7 + r[2][1] for r in rows], dtype=np.int8),
                        good=np.stack([r[3] for r in rows]), value=np.array([r[4] for r in rows], dtype=np.int8))
    print(f"jeu de test : {len(rows)} positions -> {PATH} ({time.time() - t0:.0f} s) ; "
          + ", ".join(f"{'X' if k[0] == 1 else 'O'} {'gain' if k[1] else 'nulle'} : {len(v)}" for k, v in keep.items()))


# ----------------------------------------------------------------- mesure
def evaluate(ck, sims=400, dev=None, batch=600):
    from model import load_checkpoint

    dev = dev or ("cuda" if torch.cuda.is_available() else "cpu")
    d = np.load(PATH)
    ev = Evaluator(load_checkpoint(str(ck), dev), dev)
    oracle = TablebaseOracle(None)  # aucune base, aucun solveur
    n = len(d["player"])
    pol_ok = np.zeros(n, bool)
    mcts_ok = np.zeros(n, bool)
    for a in range(0, n, batch):
        idx = range(a, min(n, a + batch))
        roots, xs = [], []
        for i in idx:
            b = d["board"][i].reshape(7, 7).astype(np.int8)
            li = int(d["lm"][i])
            lm = (li // 7, li % 7)
            p = int(d["player"][i])
            roots.append(make_root(b, p, lm, oracle, use_oracle=False))
            xs.append(encode_planes(b, p, lm))
        _, logits, _ = ev(np.stack(xs))
        run_search(roots, sims, [ev] * len(roots), oracle)
        for j, i in enumerate(idx):
            legal = legal_mask(d["board"][i].reshape(7, 7), int(d["player"][i]),
                               divmod(int(d["lm"][i]), 7)).reshape(-1)
            pol_ok[i] = d["good"][i][int(np.argmax(np.where(legal, logits[j], -1e9)))]
            mcts_ok[i] = d["good"][i][int(np.argmax(visit_policy(roots[j])))]
    out = {"positions": n, "simulations": sims,
           "recherche": round(float(mcts_ok.mean()), 4), "politique_seule": round(float(pol_ok.mean()), 4)}
    for p, side in ((1, "X"), (2, "O")):
        for v, name in ((1, "gain"), (0, "nulle")):
            m = (d["player"] == p) & (d["value"] == v)
            if m.any():
                out[f"{side}_{name}"] = round(float(mcts_ok[m].mean()), 4)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--gen-ck", default="run/champions/gen_015.pt")
    ap.add_argument("--ck", nargs="*", default=[])
    ap.add_argument("--sims", type=int, default=400)
    a = ap.parse_args()
    if a.build:
        build(a.gen_ck)
    for ck in a.ck:
        t = time.time()
        r = evaluate(ck, a.sims)
        print(json.dumps({"checkpoint": ck, **r, "secondes": round(time.time() - t)}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
