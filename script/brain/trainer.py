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
    xs, pis, vs, var = [], [], [], []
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
        var.append(np.full(len(v), f.name.startswith("varied")))
        total += len(d["value"])
        if total >= max_positions:
            break
    if not xs:
        return None
    return {
        "x": torch.from_numpy(np.concatenate(xs)[:max_positions]).to(device),
        "pi": torch.from_numpy(np.concatenate(pis)[:max_positions].astype(np.float32)).to(device),
        "value": torch.from_numpy(np.concatenate(vs)[:max_positions].astype(np.int64)).to(device),
        "varied": torch.from_numpy(np.flatnonzero(np.concatenate(var)[:max_positions])).to(device),
    }


VARIED_SHARE = 1 / 3  # part visée des parties contre adversaires variés dans l'auto-jeu appris
VARIED_EPOCHS = 12  # ... sans revoir chaque position plus de ~12 fois (x 8 symétries possibles)


def varied_share(sp, steps, b_sp):
    if sp is None or b_sp <= 0:
        return 0.0
    return min(VARIED_SHARE, VARIED_EPOCHS * len(sp["varied"]) / max(1, steps * b_sp))


def sample_sp(sp, b, share, dev):
    """Indices d'auto-jeu : une part `share` vient des parties contre adversaires variés."""
    idx = torch.randint(0, len(sp["value"]), (b,), device=dev)
    k = int(np.random.binomial(b, share)) if share > 0 else 0
    if k:
        idx[:k] = sp["varied"][torch.randint(0, len(sp["varied"]), (k,), device=dev)]
    return idx


_TB_CACHE = {}
PROOF_SAMPLE = 400_000
TB2_DIR = DATA_DIR / "tb2"
MIX = {"tb2": 0.75, "preuves": 0.10, "non_perte": 0.15}  # part de chaque source dans le lot « base »


def unpack(xp: torch.Tensor) -> torch.Tensor:
    """(b,25) uint8 empaqueté -> (b,4,7,7) uint8."""
    sh = torch.arange(8, device=xp.device, dtype=torch.uint8)
    bits = (xp.unsqueeze(-1) >> sh) & 1
    return bits.reshape(len(xp), 200)[:, :196].reshape(-1, 4, 7, 7)


def _pack_planes(x: np.ndarray) -> np.ndarray:
    return np.packbits(x.reshape(len(x), -1).astype(bool), axis=1, bitorder="little")


def _nonloss_packed():
    """Positions des preuves de non-perte : coup sûr connu, valeur inconnue (-1)."""
    cache = DATA_DIR / "nonloss_packed.npz"
    if cache.exists():
        d = np.load(cache)
        return d["x"], d["move"]
    from export_tb2 import encode_boards

    d = np.load(DATA_DIR / "nonlossbook.npz")
    k = d["keys"]
    li = k[:, 50].astype(np.int64)
    x, _ = encode_boards(k[:, :49], k[:, 49].astype(np.int64), li // 7, li % 7)
    np.savez(cache, x=x, move=d["moves"])
    return x, d["moves"]


def tablebase_data(device):
    """Données « base » en mémoire GPU. Avec data/tb2 (grand échantillon de la base complète) :
    sources empaquetées tb2 + preuves de gain + preuves de non-perte, tirées selon MIX."""
    if device in _TB_CACHE:
        return _TB_CACHE[device]
    if (TB2_DIR / "meta.json").exists():
        from export_tb2 import load_tb2

        t = load_tb2("train")
        src = {"tb2": (np.asarray(t["x"]), np.asarray(t["move"]), np.asarray(t["value"]))}
        pf = np.load(DATA_DIR / "proofs.npz")
        src["preuves"] = (_pack_planes(pf["x"]), pf["move"], pf["value"])
        if (DATA_DIR / "nonlossbook.npz").exists():
            xn, mn = _nonloss_packed()
            src["non_perte"] = (xn, mn, np.full(len(mn), -1, dtype=np.int8))
        tb = {"packed": True, "sources": {}}
        for name, (x, m, v) in src.items():
            tb["sources"][name] = {"x": torch.from_numpy(np.ascontiguousarray(x)).to(device),
                                   "move": torch.from_numpy(m.astype(np.int8)).to(device),
                                   "value": torch.from_numpy(v.astype(np.int8)).to(device)}
        tb["n"] = sum(len(s["value"]) for s in tb["sources"].values())
        _TB_CACHE[device] = tb
        return tb
    tb = load_npz(DATA_DIR / "train.npz", device)
    pf = DATA_DIR / "proofs.npz"
    if pf.exists():
        d = np.load(pf)
        idx = np.random.default_rng(0).choice(len(d["value"]), size=min(PROOF_SAMPLE, len(d["value"])), replace=False)
        tb["x"] = torch.cat([tb["x"], torch.from_numpy(d["x"][idx]).to(device)])
        tb["move"] = torch.cat([tb["move"], torch.from_numpy(d["move"][idx].astype(np.int64)).to(device)])
        tb["value"] = torch.cat([tb["value"], torch.from_numpy(d["value"][idx].astype(np.int64)).to(device)])
    tb["n"] = len(tb["value"])
    _TB_CACHE[device] = tb
    return tb


def sample_tb(tb, b, dev):
    """Lot de b positions « base » : (x (b,4,7,7), move, value)."""
    if not tb.get("packed"):
        it = torch.randint(0, len(tb["value"]), (b,), device=dev)
        return tb["x"][it], tb["move"][it], tb["value"][it]
    names = [n for n in MIX if n in tb["sources"]]
    w = np.array([MIX[n] for n in names])
    counts = np.random.multinomial(b, w / w.sum())
    xs, ms, vs = [], [], []
    for n, k in zip(names, counts):
        if k == 0:
            continue
        s = tb["sources"][n]
        it = torch.randint(0, len(s["value"]), (int(k),), device=dev)
        xs.append(unpack(s["x"][it])); ms.append(s["move"][it].long()); vs.append(s["value"][it].long())
    return torch.cat(xs), torch.cat(ms), torch.cat(vs)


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
    share = varied_share(sp, steps, b_sp)
    log(f"challenger : {n_sp} positions d'auto-jeu, {tb['n']} de la base, {steps} pas")
    log(f"adversaires variés : {0 if sp is None else len(sp['varied'])} positions, {share:.1%} de l'auto-jeu appris")
    t0 = time.time()
    rv = rp = 0.0
    for step in range(steps):
        frac = step / steps
        g_lr = lr * min(1.0, (step + 1) / 200) * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * frac)))
        for g in opt.param_groups:
            g["lr"] = g_lr
        loss_v = loss_p = 0.0
        # partie base : cible coup unique
        xb, mb, yt = sample_tb(tb, b_tb, dev)
        sym = torch.randint(0, 8, (b_tb,), device=dev)
        xt, mt = aug(xb, mb, sym)
        xs_list, ys_list = [xt], [yt]
        if b_sp > 0:
            isp = sample_sp(sp, b_sp, share, dev)
            ssp = torch.randint(0, 8, (b_sp,), device=dev)
            xsp, _ = aug(sp["x"][isp], torch.full((b_sp,), -1, device=dev, dtype=torch.long), ssp)
            pi = torch.gather(sp["pi"][isp], 1, aug.inv[ssp])
            xs_list.append(xsp); ys_list.append(sp["value"][isp])
        x = torch.cat(xs_list).float()
        y = torch.cat(ys_list)
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=dev == "cuda"):
            v, p = net(x)
        v, p = v.float(), p.float()
        loss_v = F.cross_entropy(v, y, ignore_index=-1)  # -1 : valeur inconnue (non-perte)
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
