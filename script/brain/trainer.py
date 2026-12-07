"""
Entraînement d'un challenger : part du champion, apprend sur une fenêtre glissante des
dernières parties d'auto-jeu MÉLANGÉE avec des positions de la tablebase et du livre
prouvé (data/train.npz) pour ne pas oublier les fins de partie.
"""

from __future__ import annotations

import math
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from common import DATA_DIR
from dataset import SymAug, load_npz
from model import BrainNet


def load_selfplay(files, device, max_positions):
    """Charge les derniers fichiers d'auto-jeu (les plus récents d'abord) jusqu'à max_positions."""
    xs, pis, vs = [], [], []
    total = 0
    for f in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True):
        d = np.load(f)
        v = d["value"]
        ex = f.with_name(f.stem + ".exact.npy")
        if ex.exists():  # valeurs exactes calculées après coup (label_exact.py) : remplacent le résultat de la partie
            e = np.load(ex)
            if len(e) == len(v):
                v = np.where(e >= 0, e, v).astype(np.int8)
        xs.append(d["x"]); pis.append(d["pi"]); vs.append(v)
        total += len(d["value"])
        if total >= max_positions:
            break
    if not xs:
        return None
    return {
        "x": torch.from_numpy(np.concatenate(xs)[:max_positions]).to(device),
        "pi": torch.from_numpy(np.concatenate(pis)[:max_positions].astype(np.float32)).to(device),
        "value": torch.from_numpy(np.concatenate(vs)[:max_positions].astype(np.int64)).to(device),
    }


_TB_CACHE = {}
PROOF_SAMPLE = 400_000


def tablebase_data(device):
    if device not in _TB_CACHE:
        tb = load_npz(DATA_DIR / "train.npz", device)
        pf = DATA_DIR / "proofs.npz"
        if pf.exists():
            # positions de milieu de partie PROUVÉES gagnantes (certificats des premiers coups),
            # sous-échantillonnées pour ne pas déséquilibrer les valeurs
            d = np.load(pf)
            idx = np.random.default_rng(0).choice(len(d["value"]), size=min(PROOF_SAMPLE, len(d["value"])), replace=False)
            tb["x"] = torch.cat([tb["x"], torch.from_numpy(d["x"][idx]).to(device)])
            tb["move"] = torch.cat([tb["move"], torch.from_numpy(d["move"][idx].astype(np.int64)).to(device)])
            tb["value"] = torch.cat([tb["value"], torch.from_numpy(d["value"][idx].astype(np.int64)).to(device)])
        _TB_CACHE[device] = tb
    return _TB_CACHE[device]


def train_challenger(champion_ck, selfplay_files, out_ck, *, steps=4000, bs=1024, lr=5e-4,
                     tb_fraction=0.7, window=600_000, device=None, log=print,
                     sp_epochs=4.0, min_steps=1000, init_ck=None, fresh_config=None):
    """init_ck : poids de départ (par défaut le champion) ; fresh_config : nouveau réseau
    (ex. {"blocks": 10, "ch": 128}) appris depuis zéro sur les données (distillation)."""
    dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
    if fresh_config:
        net = BrainNet(**fresh_config).to(dev)
    else:
        ck = torch.load(init_ck or champion_ck, map_location=dev, weights_only=False)
        net = BrainNet(**ck["config"]).to(dev)
        net.load_state_dict(ck["model"])
    net.train()
    sp = load_selfplay(selfplay_files, dev, window)
    tb = tablebase_data(dev)
    aug = SymAug(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=1e-4)
    n_sp = 0 if sp is None else len(sp["value"])
    b_tb = bs if n_sp == 0 else int(bs * tb_fraction)
    b_sp = bs - b_tb
    if n_sp > 0:
        # Chaque position d'auto-jeu vue ~sp_epochs fois : avec peu de parties, on évite
        # de les apprendre par cœur (et d'oublier la base).
        steps = int(min(steps, max(min_steps, sp_epochs * n_sp / max(b_sp, 1))))
    log(f"challenger : {n_sp} positions d'auto-jeu, {len(tb['value'])} de la base, {steps} pas")
    t0 = time.time()
    rv = rp = 0.0
    for step in range(steps):
        frac = step / steps
        g_lr = lr * min(1.0, (step + 1) / 200) * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * frac)))
        for g in opt.param_groups:
            g["lr"] = g_lr
        loss_v = loss_p = 0.0
        # partie base : cible coup unique
        it = torch.randint(0, len(tb["value"]), (b_tb,), device=dev)
        sym = torch.randint(0, 8, (b_tb,), device=dev)
        xt, mt = aug(tb["x"][it], tb["move"][it], sym)
        yt = tb["value"][it]
        xs_list, ys_list = [xt], [yt]
        if b_sp > 0:
            isp = torch.randint(0, n_sp, (b_sp,), device=dev)
            ssp = torch.randint(0, 8, (b_sp,), device=dev)
            xsp, _ = aug(sp["x"][isp], torch.full((b_sp,), -1, device=dev, dtype=torch.long), ssp)
            pi = torch.gather(sp["pi"][isp], 1, aug.inv[ssp])
            xs_list.append(xsp); ys_list.append(sp["value"][isp])
        x = torch.cat(xs_list).float()
        y = torch.cat(ys_list)
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=dev == "cuda"):
            v, p = net(x)
        v, p = v.float(), p.float()
        loss_v = F.cross_entropy(v, y)
        logp = F.log_softmax(p, 1)
        has = mt >= 0
        lp_tb = -logp[:b_tb][has].gather(1, mt[has].unsqueeze(1)).mean() if has.any() else 0.0
        if b_sp > 0:
            lp_sp = -(pi * logp[b_tb:]).sum(1).mean()
            loss_p = tb_fraction * lp_tb + (1 - tb_fraction) * lp_sp
        else:
            loss_p = lp_tb
        loss = loss_v + loss_p
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        rv = 0.98 * rv + 0.02 * loss_v.item() if step else loss_v.item()
        lpv = float(loss_p.detach()) if torch.is_tensor(loss_p) else float(loss_p)
        rp = 0.98 * rp + 0.02 * lpv if step else lpv
        if (step + 1) % 1000 == 0:
            log(f"  pas {step + 1}/{steps}  perte valeur {rv:.3f}  politique {rp:.3f}  ({time.time() - t0:.0f} s)")
    net.eval()
    Path(out_ck).parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model": net.state_dict(), "config": net.config, "parent": str(champion_ck)}, out_ck)
    return {"steps": steps, "selfplay_positions": n_sp, "loss_v": rv, "loss_p": rp,
            "secondes": round(time.time() - t0, 1)}
