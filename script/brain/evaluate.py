"""
Mesure un checkpoint sur le jeu de test (positions jamais vues à l'entraînement).

- précision du résultat (gain/nulle/perte), par couche et pour le livre exact ;
- précision du coup : identique au best_move de la base, et « coup juste »
  (le coup proposé garde la valeur exacte de la position, vérifié dans la base
  en LECTURE SEULE) ;
- calibrage : quand le modèle annonce p % de gain, combien de fois c'est un gain ;
  Brier sur le score attendu (gain 1, nulle 0,5, perte 0) pour comparer à
  engine_scale.json (avec réserve : pas les mêmes positions).

  python evaluate.py [--ck checkpoints/best.pt] [--juste 6000]
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch

from common import DATA_DIR, DEFAULT_DB, board_from_blob, is_win, legal_mask, open_ro
from dataset import load_npz
from model import load_checkpoint
from solver.position_hasher import HASHER

HERE = Path(__file__).resolve().parent


def move_is_right(conn, h, mv):
    """True/False si le coup mv garde la valeur exacte ; None si invérifiable."""
    row = conn.execute(
        "SELECT result,current_player,pos_last_move_row,pos_last_move_col,board_blob FROM positions WHERE hash=?",
        (h,),
    ).fetchone()
    if row is None:
        return None
    res, pl, lmr, lmc, blob = row
    if res == "L":
        return None
    board = board_from_blob(blob)
    r, c = divmod(int(mv), 7)
    b = board.copy()
    b[r, c] = pl
    if is_win(b, r, c):
        return True
    if not (b == 0).any():
        return res == "D"
    nxt = 3 - pl
    if not legal_mask(b, nxt, (r, c)).any():
        return res == "D"
    k = conn.execute("SELECT result FROM positions WHERE hash=?", (HASHER.hash_key(b, nxt, (r, c)),)).fetchone()
    if k is None:
        return None
    return (res == "W" and k[0] == "L") or (res == "D" and k[0] == "D")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ck", default=str(HERE / "checkpoints" / "best.pt"))
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--juste", type=int, default=6000, help="positions vérifiées pour le « coup juste »")
    a = ap.parse_args()

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    net = load_checkpoint(a.ck, dev)
    d = load_npz(DATA_DIR / "test.npz", dev)
    probs, pol = [], []
    with torch.no_grad():
        for i in range(0, len(d["value"]), 8192):
            v, p = net(d["x"][i : i + 8192].float())
            probs.append(torch.softmax(v.float(), 1).cpu())
            pol.append(p.float().argmax(1).cpu())
    P = torch.cat(probs).numpy()
    pm = torch.cat(pol).numpy()
    y = d["value"].cpu().numpy()
    mv = d["move"].cpu().numpy()
    layer = d["layer"].cpu().numpy()
    src = d["source"].cpu().numpy()
    hashes = d["hash"]
    pred = P.argmax(1)
    rep = {"checkpoint": a.ck, "n_test": int(len(y))}

    rep["precision_resultat"] = round(float((pred == y).mean()), 4)
    has = mv >= 0
    rep["precision_coup_identique"] = round(float((pm[has] == mv[has]).mean()), 4)
    per = {}
    for L in sorted(set(layer[src == 0].tolist())):
        s = (src == 0) & (layer == L)
        per[int(L)] = {"n": int(s.sum()), "resultat": round(float((pred[s] == y[s]).mean()), 4),
                       "coup_identique": round(float((pm[s & has] == mv[s & has]).mean()), 4)}
    rep["par_couche"] = per
    b = src == 1
    if b.any():
        rep["livre_exact"] = {"n": int(b.sum()), "resultat": round(float((pred[b] == y[b]).mean()), 4),
                              "coup_identique": round(float((pm[b & has] == mv[b & has]).mean()), 4)}
    # matrice de confusion (lignes = vrai, colonnes = prédit)
    cm = np.zeros((3, 3), dtype=int)
    for t, q in zip(y, pred):
        cm[t, q] += 1
    rep["confusion_vrai_x_predit (gain,nulle,perte)"] = cm.tolist()

    # Coup juste, vérifié dans la base (positions W et D de la tablebase)
    conn = open_ro(a.db)
    rng = np.random.default_rng(0)
    cand = np.nonzero((src == 0) & (y != 2))[0]
    cand = rng.choice(cand, size=min(a.juste, len(cand)), replace=False)
    ok = defaultdict(int)
    tot = defaultdict(int)
    for i in cand:
        r = move_is_right(conn, str(hashes[i]), pm[i])
        if r is None:
            continue
        k = "gain" if y[i] == 0 else "nulle"
        tot[k] += 1
        ok[k] += int(r)
    rep["coup_juste"] = {k: {"n": tot[k], "taux": round(ok[k] / tot[k], 4)} for k in tot}

    # Calibrage de P(gain)
    pw = P[:, 0]
    bins = np.linspace(0, 1, 11)
    cal = []
    ece = 0.0
    for lo, hi in zip(bins[:-1], bins[1:]):
        s = (pw >= lo) & (pw < hi if hi < 1 else pw <= hi)
        if s.sum() == 0:
            continue
        obs = float((y[s] == 0).mean())
        prd = float(pw[s].mean())
        ece += s.sum() / len(y) * abs(obs - prd)
        cal.append({"annonce": f"{int(lo * 100)}-{int(hi * 100)} %", "n": int(s.sum()),
                    "annonce_moyen": round(prd, 3), "gain_reel": round(obs, 3)})
    rep["calibrage_gain"] = cal
    rep["ece_gain"] = round(float(ece), 4)
    # Brier sur le score attendu (comparable à engine_scale.json, couches 8-10)
    exp_score = P[:, 0] + 0.5 * P[:, 1]
    target = np.array([1.0, 0.5, 0.0])[y]
    s = (src == 0) & (layer >= 8)
    rep["brier_score_attendu_couches_8_10"] = round(float(((exp_score[s] - target[s]) ** 2).mean()), 5)
    rep["brier_score_attendu_tout"] = round(float(((exp_score - target) ** 2).mean()), 5)
    # Brier 3 classes (multiclasse)
    oh = np.eye(3)[y]
    rep["brier_3_classes"] = round(float(((P - oh) ** 2).sum(1).mean()), 5)

    out = HERE / "checkpoints" / "eval.json"
    out.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rep, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
