"""Chargement des fichiers .npz et augmentation par les 8 symétries (sur GPU)."""

from __future__ import annotations

import numpy as np
import torch

from common import SYM_PERM


def load_npz(path, device):
    d = np.load(path)
    x = d["x"]
    value, move = d["value"], d["move"]
    # Lignes « fantômes » : le dernier coup n'est pas une pierre adverse -> écartées.
    lm = x[:, 3].reshape(len(x), -1)
    opp = x[:, 1].reshape(len(x), -1)
    has_lm = lm.any(1)
    ok = ~has_lm | (lm & opp).any(1)
    out = {
        "x": torch.from_numpy(x[ok]).to(device),
        "value": torch.from_numpy(value[ok].astype(np.int64)).to(device),
        "move": torch.from_numpy(move[ok].astype(np.int64)).to(device),
        "layer": torch.from_numpy(d["layer"][ok].astype(np.int64)).to(device),
        "source": torch.from_numpy(d["source"][ok].astype(np.int64)).to(device),
    }
    out["hash"] = d["hash"][ok]
    out["n_dropped"] = int((~ok).sum())
    return out


class SymAug:
    """Applique une symétrie aléatoire par exemple : plans et coup cible."""

    def __init__(self, device):
        perm = torch.from_numpy(SYM_PERM).to(device)  # perm[s, i] = destination de i
        inv = torch.empty_like(perm)
        for s in range(8):
            inv[s, perm[s]] = torch.arange(49, device=device)
        self.perm, self.inv = perm, inv

    def __call__(self, x, move, sym=None):
        b = x.shape[0]
        if sym is None:
            sym = torch.randint(0, 8, (b,), device=x.device)
        idx = self.inv[sym]  # (B,49) : case source pour chaque case destination
        xf = x.reshape(b, x.shape[1], 49)
        xf = torch.gather(xf, 2, idx.unsqueeze(1).expand(-1, x.shape[1], -1))
        mv = move.clone()
        has = mv >= 0
        mv[has] = self.perm[sym[has], mv[has]]
        return xf.reshape_as(x), mv
