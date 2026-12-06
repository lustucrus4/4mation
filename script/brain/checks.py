"""
Contrôle anti-régression d'un cerveau, sur le jeu de test de la base (jamais vu) :
  - précision du résultat (gain/nulle/perte) ;
  - « coup juste » : le coup préféré du réseau (sans recherche) garde-t-il le gain ou
    la nulle prouvés ? Vérifié dans la tablebase (LECTURE SEULE).
"""

from __future__ import annotations

import numpy as np
import torch

from common import DATA_DIR, DEFAULT_DB, open_ro
from dataset import load_npz
from evaluate import move_is_right

_TEST = {}


def quick_metrics(net, device, n_juste=3000, db=DEFAULT_DB):
    if device not in _TEST:
        _TEST[device] = load_npz(DATA_DIR / "test.npz", device)
    d = _TEST[device]
    preds, pols = [], []
    net.eval()
    with torch.no_grad():
        for i in range(0, len(d["value"]), 8192):
            v, p = net(d["x"][i : i + 8192].float())
            preds.append(v.argmax(1).cpu())
            pols.append(p.argmax(1).cpu())
    pred = torch.cat(preds).numpy()
    pm = torch.cat(pols).numpy()
    y = d["value"].cpu().numpy()
    src = d["source"].cpu().numpy()
    acc = float((pred == y).mean())
    conn = open_ro(db)
    rng = np.random.default_rng(0)  # toujours le même échantillon : comparable d'une génération à l'autre
    cand = np.nonzero((src == 0) & (y != 2))[0]
    cand = rng.choice(cand, size=min(n_juste, len(cand)), replace=False)
    ok = tot = 0
    for i in cand:
        r = move_is_right(conn, str(d["hash"][i]), pm[i])
        if r is None:
            continue
        tot += 1
        ok += int(r)
    conn.close()
    return {"precision_resultat": round(acc, 5), "coup_juste": round(ok / max(tot, 1), 5), "n_coup_juste": tot}
