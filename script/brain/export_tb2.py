"""
Grand échantillon de la tablebase complète (tablebase_regle_nulle.db, LECTURE SEULE).

Deux passes séquentielles par rowid (requêtes courtes de 2 M lignes, lecture seule) :
  1. comptage par couche (cases vides) et résultat ;
  2. tirage avec un taux par (couche, résultat) pour atteindre les quotas :
     couches paires (O au trait) renforcées, classes gain / nulle / perte équilibrées.

Sortie compacte (data/tb2/) : plans 4x7x7 empaquetés en 25 octets par position.
  {train,test}_x.bin (n,25) uint8 ; _value.bin int8 (0 gain,1 nulle,2 perte) ;
  _move.bin int8 (-1 si aucun) ; _layer.bin int8 ; meta.json (n de chaque partie)
Jeu de test : hash dont les bits bas % 50 == 0 (~2 %).

  python export_tb2.py --total 30000000
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from common import DATA_DIR, DEFAULT_DB, open_ro

OUT = DATA_DIR / "tb2"
CHUNK = 2_000_000
RES = {"W": 0, "D": 1, "L": 2}

# voisins (8 directions) : NB[i, j] = j voisin de i
NB = np.zeros((49, 49), dtype=bool)
for r in range(7):
    for c in range(7):
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if (dr or dc) and 0 <= r + dr < 7 and 0 <= c + dc < 7:
                    NB[r * 7 + c, (r + dr) * 7 + c + dc] = True


def encode(blobs, players, lmr, lmc):
    """Plans empaquetés (n,25) pour un lot de lignes."""
    n = len(blobs)
    raw = np.frombuffer(b"".join(bytes(b).ljust(13, b"\0")[:13] for b in blobs), dtype=np.uint8).reshape(n, 13)
    board = np.stack([(raw >> s) & 3 for s in (0, 2, 4, 6)], axis=2).reshape(n, 52)[:, :49]
    return encode_boards(board, players, lmr, lmc)


def encode_boards(board, players, lmr, lmc):
    """board (n,49) 0/1/2 -> plans empaquetés (n,25) et masque des coups légaux."""
    n = len(board)
    pl = players.astype(np.uint8)[:, None]
    mine = board == pl
    opp = (board != 0) & ~mine
    empty = board == 0
    has_lm = lmr >= 0
    li = np.where(has_lm, lmr * 7 + lmc, 0)
    legal = NB[li] & empty
    none = has_lm & ~legal.any(1)
    if none.any():
        near = (opp[none].astype(np.uint8) @ NB.astype(np.uint8)) > 0
        legal[none] = near & empty[none]
    legal[~has_lm] = empty[~has_lm]
    last = np.zeros((n, 49), dtype=bool)
    last[np.flatnonzero(has_lm), li[has_lm]] = True
    planes = np.concatenate([mine, opp, legal, last], axis=1)  # (n,196)
    return np.packbits(planes, axis=1, bitorder="little"), legal


def count_pass(conn, max_rowid, log):
    counts = {}
    t0 = time.time()
    for a in range(0, max_rowid + 1, CHUNK):
        for layer, res, k in conn.execute(
                "SELECT empty_cells,result,count(*) FROM positions WHERE rowid BETWEEN ? AND ? GROUP BY 1,2",
                (a, a + CHUNK - 1)):
            if layer is not None and 1 <= layer <= 10 and res in RES:
                counts[(layer, res)] = counts.get((layer, res), 0) + k
        if (a // CHUNK) % 25 == 0:
            log(f"  comptage : rowid {a:,} ({time.time() - t0:.0f} s)")
    return counts


def quotas(counts, total):
    per = {}
    weights = {L: (1.5 if L % 2 == 0 else 1.0) for L in range(1, 11)}  # paires : O au trait
    wsum = sum(weights.values())
    for L in range(1, 11):
        q_layer = int(total * weights[L] / wsum)
        avail = {r: counts.get((L, r), 0) for r in RES}
        alloc, left = {}, q_layer
        order = sorted(RES, key=lambda r: avail[r])  # remplissage égal, les classes rares d'abord
        for i, r in enumerate(order):
            alloc[r] = min(avail[r], left // (len(order) - i))
            left -= alloc[r]
        for r in RES:
            per[(L, r)] = alloc[r] / avail[r] if avail[r] else 0.0
    return per


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--total", type=int, default=30_000_000)
    ap.add_argument("--test-mod", type=int, default=50)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    logf = open(OUT / "export.log", "a", encoding="utf-8")

    def log(m):
        line = f"{time.strftime('%H:%M:%S')}  {m}"
        print(line, flush=True)
        logf.write(line + "\n"); logf.flush()

    conn = open_ro(a.db)
    max_rowid = conn.execute("SELECT max(rowid) FROM positions").fetchone()[0]
    t0 = time.time()
    cpath = OUT / "counts.json"
    if cpath.exists():
        counts = {tuple((int(k.split(":")[0]), k.split(":")[1])): v for k, v in json.loads(cpath.read_text()).items()}
    else:
        log(f"passe 1 : comptage de {max_rowid:,} lignes")
        counts = count_pass(conn, max_rowid, log)
        cpath.write_text(json.dumps({f"{L}:{r}": v for (L, r), v in sorted(counts.items())}, indent=1))
    log(f"comptage : {sum(counts.values()):,} positions couches 1-10 ({time.time() - t0:.0f} s)")
    rate = quotas(counts, a.total)
    case = " ".join(f"WHEN empty_cells={L} AND result='{r}' THEN {int(p * 1_000_000)}"
                    for (L, r), p in rate.items() if p > 0)
    sql = ("SELECT hash,result,best_move_row,best_move_col,current_player,pos_last_move_row,pos_last_move_col,"
           "board_blob,empty_cells FROM positions WHERE rowid BETWEEN ? AND ? AND empty_cells BETWEEN 1 AND 10 "
           f"AND (abs(random()) % 1000000) < (CASE {case} ELSE 0 END)")
    files = {s: {k: open(OUT / f"{s}_{k}.bin", "wb") for k in ("x", "value", "move", "layer")} for s in ("train", "test")}
    n = {"train": 0, "test": 0}
    got = {}
    log("passe 2 : tirage")
    t1 = time.time()
    for a0 in range(0, max_rowid + 1, CHUNK):
        rows = conn.execute(sql, (a0, a0 + CHUNK - 1)).fetchall()
        rows = [r for r in rows if r[7] is not None and r[4] in (1, 2) and r[1] in RES]
        if not rows:
            continue
        h = [r[0] for r in rows]
        res = np.array([RES[r[1]] for r in rows], dtype=np.int8)
        bmr = np.array([-1 if r[2] is None else r[2] for r in rows], dtype=np.int64)
        bmc = np.array([-1 if r[3] is None else r[3] for r in rows], dtype=np.int64)
        pl = np.array([r[4] for r in rows], dtype=np.int64)
        lmr = np.array([-1 if r[5] is None else r[5] for r in rows], dtype=np.int64)
        lmc = np.array([-1 if r[6] is None else r[6] for r in rows], dtype=np.int64)
        layer = np.array([r[8] for r in rows], dtype=np.int8)
        x, legal = encode([r[7] for r in rows], pl, lmr, lmc)
        mv = np.where(bmr >= 0, bmr * 7 + bmc, -1)
        okm = (mv >= 0) & legal[np.arange(len(mv)), np.clip(mv, 0, 48)]
        mv = np.where(okm, mv, -1).astype(np.int8)
        test = np.array([int(s[8:], 16) % a.test_mod == 0 for s in h])
        for s, m in (("train", ~test), ("test", test)):
            f = files[s]
            f["x"].write(x[m].tobytes()); f["value"].write(res[m].tobytes())
            f["move"].write(mv[m].tobytes()); f["layer"].write(layer[m].tobytes())
            n[s] += int(m.sum())
        for L, v in zip(layer.tolist(), res.tolist()):
            got[f"{L}:{v}"] = got.get(f"{L}:{v}", 0) + 1
        if (a0 // CHUNK) % 10 == 0:
            log(f"  rowid {a0:,} : {n['train']:,} train / {n['test']:,} test ({time.time() - t1:.0f} s)")
    for s in files.values():
        for f in s.values():
            f.close()
    meta = {"n_train": n["train"], "n_test": n["test"], "par_couche_classe": dict(sorted(got.items())),
            "duree_s": round(time.time() - t0), "total_demande": a.total}
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    log(f"fini : {n['train']:,} train, {n['test']:,} test en {time.time() - t0:.0f} s")


def load_tb2(split="train"):
    """Tableaux memmap (x empaqueté (n,25), value, move, layer)."""
    meta = json.loads((OUT / "meta.json").read_text(encoding="utf-8"))
    n = meta[f"n_{split}"]
    return {"x": np.memmap(OUT / f"{split}_x.bin", dtype=np.uint8, mode="r", shape=(n, 25)),
            **{k: np.memmap(OUT / f"{split}_{k}.bin", dtype=np.int8, mode="r", shape=(n,))
               for k in ("value", "move", "layer")}}


if __name__ == "__main__":
    main()
