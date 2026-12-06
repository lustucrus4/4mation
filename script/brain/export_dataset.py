"""
Extrait un échantillon d'entraînement depuis la tablebase (LECTURE SEULE).

- Positions : échantillon équilibré par couche (cases vides) et par résultat
  (gain / nulle / perte pour le trait), tiré par pages courtes à partir de points
  de départ aléatoires dans l'index idx_positions_layer_hash
  (WHERE empty_cells=? AND hash>? ORDER BY hash LIMIT n). Chaque requête est
  brève : aucune longue transaction de lecture qui gênerait l'écriture en cours.
- Livre d'ouverture : toutes les lignes exact=1 (valeur prouvée).
- Jeu de test : ~2 % mis à part selon le hash (bits bas = le plateau, donc les
  variantes d'un même plateau avec un autre dernier coup tombent du même côté).

Sortie : data/train.npz, data/test.npz (+ data/meta.json).
  x       uint8 (n,4,7,7)  plans : trait, adverse, coups légaux, dernier coup
  value   int8  (n,)       0 gain, 1 nulle, 2 perte (pour le trait)
  move    int8  (n,)       best_move r*7+c, ou -1
  layer   int8  (n,)       cases vides
  source  int8  (n,)       0 tablebase, 1 livre d'ouverture exact
  hash    str   (n,)

Usage : python export_dataset.py --total 2000000 [--layers 1-10] [--test-mod 50]
"""

from __future__ import annotations

import argparse
import json
import random
import time
from collections import Counter

import numpy as np

from common import DATA_DIR, DEFAULT_DB, RESULT_TO_CLASS, board_from_blob, encode_planes, legal_mask, open_ro

COLS = "hash,result,best_move_row,best_move_col,current_player,pos_last_move_row,pos_last_move_col,board_blob"


def is_test(h: str, mod: int) -> bool:
    return int(h[8:], 16) % mod == 0


def sample_layer(conn, layer, per_layer, page, rng, max_pages, seen):
    """Remplit 3 seaux (gain/nulle/perte). Une classe absente de la couche (ex. perte
    à 1 case vide) est abandonnée après 3000 requêtes et son quota redistribué."""
    buckets = {0: [], 1: [], 2: []}
    active = {0, 1, 2}
    quota = per_layer // 3
    pages = 0
    while pages < max_pages and any(len(buckets[k]) < quota for k in active):
        pages += 1
        if pages == 3000:
            dead = {k for k in active if not buckets[k]}
            if dead and dead != active:
                active -= dead
                quota = per_layer // len(active)
        start = f"{rng.getrandbits(64):016x}"
        rows = conn.execute(
            f"SELECT {COLS} FROM positions WHERE empty_cells=? AND hash>? ORDER BY hash LIMIT ?",
            (layer, start, page),
        ).fetchall()
        for row in rows:
            h, res = row[0], row[1]
            cls = RESULT_TO_CLASS.get(res)
            if cls is None or cls not in active or h in seen or len(buckets[cls]) >= quota:
                continue
            seen.add(h)
            buckets[cls].append(row)
    return buckets, pages


def row_to_sample(h, res, bmr, bmc, pl, lmr, lmc, board):
    lm = (int(lmr), int(lmc)) if lmr is not None and lmr >= 0 else None
    legal = legal_mask(board, int(pl), lm)
    x = encode_planes(board, int(pl), lm, legal)
    mv = -1
    if bmr is not None and bmr >= 0 and legal[bmr, bmc]:
        mv = int(bmr) * 7 + int(bmc)
    return x, RESULT_TO_CLASS[res], mv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--total", type=int, default=2_000_000)
    ap.add_argument("--layers", default="1-10")
    ap.add_argument("--page", type=int, default=16, help="lignes par requête (petit = plus varié)")
    ap.add_argument("--test-mod", type=int, default=50, help="1/mod des positions en test (50 = 2 %%)")
    ap.add_argument("--seed", type=int, default=12345)
    ap.add_argument("--no-book", action="store_true")
    a = ap.parse_args()

    lo, hi = map(int, a.layers.split("-"))
    layers = list(range(lo, hi + 1))
    per_layer = a.total // len(layers)
    rng = random.Random(a.seed)
    conn = open_ro(a.db)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    out = {"train": {k: [] for k in ("x", "value", "move", "layer", "source", "hash")},
           "test": {k: [] for k in ("x", "value", "move", "layer", "source", "hash")}}
    counts = {}
    seen: set[str] = set()
    t0 = time.time()

    def push(split, x, v, mv, layer, src, h):
        d = out[split]
        d["x"].append(x); d["value"].append(v); d["move"].append(mv)
        d["layer"].append(layer); d["source"].append(src); d["hash"].append(h)

    for layer in layers:
        # max_pages : de quoi atteindre le quota même pour une classe à ~1 % de la couche
        buckets, pages = sample_layer(conn, layer, per_layer, a.page, rng, max_pages=per_layer * 2, seen=seen)
        c = Counter()
        for cls, rows in buckets.items():
            for (h, res, bmr, bmc, pl, lmr, lmc, blob) in rows:
                board = board_from_blob(blob)
                x, v, mv = row_to_sample(h, res, bmr, bmc, pl, lmr, lmc, board)
                push("test" if is_test(h, a.test_mod) else "train", x, v, mv, layer, 0, h)
                c[res] += 1
        counts[layer] = dict(c, pages=pages)
        print(f"couche {layer:2d} : {dict(c)}  ({pages} requêtes, {time.time() - t0:.0f} s)", flush=True)

    if not a.no_book:
        c = Counter()
        rows = conn.execute(
            "SELECT hash,result,best_move_row,best_move_col,current_player,pos_last_move_row,"
            "pos_last_move_col,board_json FROM opening_book WHERE exact=1 AND board_json IS NOT NULL"
        ).fetchall()
        for (h, res, bmr, bmc, pl, lmr, lmc, bj) in rows:
            if res not in RESULT_TO_CLASS or pl is None:
                continue
            board = np.array(json.loads(bj), dtype=np.int8)
            empty = int((board == 0).sum())
            x, v, mv = row_to_sample(h, res, bmr, bmc, pl, lmr, lmc, board)
            push("test" if is_test(h, a.test_mod) else "train", x, v, mv, min(empty, 127), 1, h)
            c[res] += 1
        counts["livre_exact"] = dict(c)
        print(f"livre exact : {dict(c)}", flush=True)

    for split, d in out.items():
        path = DATA_DIR / f"{split}.npz"
        np.savez_compressed(
            path,
            x=np.stack(d["x"]).astype(np.uint8),
            value=np.array(d["value"], dtype=np.int8),
            move=np.array(d["move"], dtype=np.int8),
            layer=np.array(d["layer"], dtype=np.int8),
            source=np.array(d["source"], dtype=np.int8),
            hash=np.array(d["hash"]),
        )
        print(f"{split} : {len(d['value'])} positions -> {path}")

    meta = {"db": a.db, "total_demande": a.total, "layers": layers, "test_mod": a.test_mod,
            "seed": a.seed, "counts": counts, "duree_s": round(time.time() - t0, 1),
            "n_train": len(out["train"]["value"]), "n_test": len(out["test"]["value"])}
    (DATA_DIR / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
