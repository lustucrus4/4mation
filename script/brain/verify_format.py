"""
Vérifie le décodage des positions de la tablebase (lecture seule) :
  1. plateau (board_blob) + joueur + dernier coup redonnent le hash stocké ;
  2. le résultat W/D/L est cohérent avec les positions filles (un coup plus loin).

Usage : python verify_format.py [--n 1000] [--db chemin]
"""

from __future__ import annotations

import argparse
import random
from collections import Counter

import numpy as np

from common import DEFAULT_DB, N, board_from_blob, is_win, legal_mask, open_ro
from solver.position_hasher import HASHER

COLS = "hash,result,best_move_row,best_move_col,current_player,pos_last_move_row,pos_last_move_col,board_blob,empty_cells"


def child_result(conn, board, player, r, c):
    """Résultat de la fille (vu du trait de la fille) : 'WIN_NOW', 'FULL', 'W'/'D'/'L' ou None."""
    b = board.copy()
    b[r, c] = player
    if is_win(b, r, c):
        return "WIN_NOW"
    if not (b == 0).any():
        return "FULL"
    nxt = 3 - player
    if not legal_mask(b, nxt, (r, c)).any():
        return "D"  # règle : pas de coup légal sur plateau non plein = nulle
    h = HASHER.hash_key(b, nxt, (r, c))
    row = conn.execute("SELECT result FROM positions WHERE hash=?", (h,)).fetchone()
    return row[0] if row else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--layers", default="1-10")
    a = ap.parse_args()
    lo, hi = map(int, a.layers.split("-"))
    conn = open_ro(a.db)
    rng = random.Random(1)
    per = a.n // (hi - lo + 1)
    stats = Counter()
    for layer in range(lo, hi + 1):
        got = 0
        while got < per:
            start = f"{rng.getrandbits(64):016x}"
            rows = conn.execute(
                f"SELECT {COLS} FROM positions WHERE empty_cells=? AND hash>? ORDER BY hash LIMIT 5",
                (layer, start),
            ).fetchall()
            for (h, res, bmr, bmc, pl, lmr, lmc, blob, ec) in rows:
                got += 1
                board = board_from_blob(blob)
                lm = (lmr, lmc) if lmr is not None and lmr >= 0 else None
                stats["lignes"] += 1
                stats["empty_ok"] += int((board == 0).sum() == ec)
                hc = HASHER.hash_key(board, pl, lm)
                hr = HASHER.raw_hash_key(board, pl, lm)
                stats["hash_canonique_ok"] += int(hc == h)
                stats["hash_brut_ok"] += int(hr == h)
                legal = legal_mask(board, pl, lm)
                if bmr is not None and bmr >= 0:
                    stats["best_move_present"] += 1
                    stats["best_move_legal"] += int(bool(legal[bmr, bmc]))
                # cohérence avec les filles
                kids = [child_result(conn, board, pl, int(r), int(c)) for r, c in zip(*np.nonzero(legal))]
                known = [k for k in kids if k is not None]
                stats["filles_connues"] += len(known)
                stats["filles_total"] += len(kids)
                # valeur de chaque fille du point de vue du trait courant
                val = {"WIN_NOW": "W", "FULL": "D", "W": "L", "D": "D", "L": "W"}
                mine = [val[k] for k in known]
                if len(known) == len(kids):
                    best = "W" if "W" in mine else ("D" if "D" in mine else "L")
                    if not kids:
                        best = "D"
                    stats["verif_complete"] += 1
                    stats["result_coherent"] += int(best == res)
                    if best != res:
                        stats[f"incoherent_{res}_vs_{best}"] += 1
                else:
                    # vérification partielle : un W prouvé chez une fille suffit à exclure L/D
                    if "W" in mine and res != "W":
                        stats["contradiction_partielle"] += 1
                if got >= per:
                    break
    for k, v in stats.items():
        print(f"{k:28s} {v}")


if __name__ == "__main__":
    main()
