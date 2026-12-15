"""
Distillation « professeur -> élève » : l'élève apprend à la fois les cibles des données
(résultat / coup de la base, politique MCTS et résultat de l'auto-jeu) et les sorties d'un
réseau professeur (valeur 3 classes et politique), calculées à la volée sur le même lot.

Sert deux fois :
  - créer le gros professeur à partir du champion (professeur = champion, élève = gros réseau neuf) ;
  - après chaque tour, distiller le professeur dans un élève de la taille de jeu (10 x 128).
"""

from __future__ import annotations

import math
import time
from pathlib import Path

import torch
import torch.nn.functional as F

from dataset import SymAug
from model import BrainNet, load_checkpoint
from trainer import load_selfplay, sample_sp, sample_tb, tablebase_data, varied_share


def train_kd(teacher_ck, selfplay_files, out_ck, *, init_ck=None, fresh_config=None, steps=6000, bs=1024,
             lr=5e-4, tb_fraction=0.6, window=1_500_000, kd_weight=0.5, device=None, log=print, parent=None):
    dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
    teacher = load_checkpoint(str(teacher_ck), dev)
    teacher.eval()
    if fresh_config:
        net = BrainNet(**fresh_config).to(dev)
    else:
        ck = torch.load(str(init_ck), map_location=dev, weights_only=False)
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
    share = varied_share(sp, steps, b_sp)
    log(f"distillation : professeur {teacher.config}, élève {net.config}, {n_sp} positions d'auto-jeu, "
        f"{tb['n']} de la base, {steps} pas, poids professeur {kd_weight}")
    t0 = time.time()
    rv = rp = 0.0
    w = kd_weight
    for step in range(steps):
        frac = step / steps
        g_lr = lr * min(1.0, (step + 1) / 300) * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * frac)))
        for g in opt.param_groups:
            g["lr"] = g_lr
        xb, mb, yt = sample_tb(tb, b_tb, dev)
        sym = torch.randint(0, 8, (b_tb,), device=dev)
        xt, mt = aug(xb, mb, sym)
        xs, ys = [xt], [yt]
        if b_sp > 0:
            isp = sample_sp(sp, b_sp, share, dev)
            ssp = torch.randint(0, 8, (b_sp,), device=dev)
            xsp, _ = aug(sp["x"][isp], torch.full((b_sp,), -1, device=dev, dtype=torch.long), ssp)
            pi = torch.gather(sp["pi"][isp], 1, aug.inv[ssp])
            xs.append(xsp); ys.append(sp["value"][isp])
        x = torch.cat(xs).float()
        y = torch.cat(ys)
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16, enabled=dev == "cuda"):
            tv, tp = teacher(x)
        tv = torch.softmax(tv.float(), 1)
        tp = torch.softmax(tp.float(), 1)
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=dev == "cuda"):
            v, p = net(x)
        v, p = v.float(), p.float()
        logv = F.log_softmax(v, 1)
        logp = F.log_softmax(p, 1)
        known = y >= 0
        hard_v = F.nll_loss(logv[known], y[known]) if known.any() else torch.zeros((), device=dev)
        soft_v = -(tv * logv).sum(1).mean()
        loss_v = (1 - w) * hard_v + w * soft_v
        has = mt >= 0
        hard_tb = -logp[:b_tb][has].gather(1, mt[has].unsqueeze(1)).mean() if has.any() else torch.zeros((), device=dev)
        hard_p = hard_tb
        if b_sp > 0:
            hard_p = tb_fraction * hard_tb - (1 - tb_fraction) * (pi * logp[b_tb:]).sum(1).mean()
        soft_p = -(tp * logp).sum(1).mean()
        loss_p = (1 - w) * hard_p + w * soft_p
        loss = loss_v + loss_p
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        rv = 0.98 * rv + 0.02 * loss_v.item() if step else loss_v.item()
        rp = 0.98 * rp + 0.02 * loss_p.item() if step else loss_p.item()
        if (step + 1) % 2000 == 0:
            log(f"  pas {step + 1}/{steps}  perte valeur {rv:.3f}  politique {rp:.3f}  ({time.time() - t0:.0f} s)")
    net.eval()
    Path(out_ck).parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model": net.state_dict(), "config": net.config, "parent": str(parent or teacher_ck)}, out_ck)
    return {"steps": steps, "selfplay_positions": n_sp, "loss_v": rv, "loss_p": rp, "secondes": round(time.time() - t0, 1)}
