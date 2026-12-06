"""
Entraînement du cerveau 4mation sur data/train.npz (carte graphique si présente).

  python train.py --minutes 15            # essai court
  python train.py --minutes 120 --resume checkpoints/last.pt

Augmentation : une des 8 symétries du plateau tirée au hasard pour chaque exemple
(le plan des coups légaux et celui du dernier coup tournent avec le plateau).
Sauvegardes : checkpoints/last.pt (régulièrement) et checkpoints/best.pt (meilleure
perte de test). Journal : checkpoints/log.csv.
"""

from __future__ import annotations

import argparse
import csv
import math
import time
from pathlib import Path

import torch
import torch.nn.functional as F

from common import DATA_DIR
from dataset import SymAug, load_npz
from model import BrainNet

CK_DIR = Path(__file__).resolve().parent / "checkpoints"


@torch.no_grad()
def evaluate(net, data, bs=8192):
    net.eval()
    n = len(data["value"])
    tot_v = tot_p = 0.0
    ok_v = ok_p = n_p = 0
    for i in range(0, n, bs):
        x = data["x"][i : i + bs].float()
        y, m = data["value"][i : i + bs], data["move"][i : i + bs]
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=x.is_cuda):
            v, p = net(x)
        v, p = v.float(), p.float()
        tot_v += F.cross_entropy(v, y, reduction="sum").item()
        ok_v += (v.argmax(1) == y).sum().item()
        has = m >= 0
        if has.any():
            tot_p += F.cross_entropy(p[has], m[has], reduction="sum").item()
            ok_p += (p[has].argmax(1) == m[has]).sum().item()
            n_p += has.sum().item()
    net.train()
    return {"v_loss": tot_v / n, "v_acc": ok_v / n, "p_loss": tot_p / max(n_p, 1), "p_acc": ok_p / max(n_p, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=15)
    ap.add_argument("--bs", type=int, default=1024)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--wd", type=float, default=1e-4)
    ap.add_argument("--blocks", type=int, default=6)
    ap.add_argument("--ch", type=int, default=64)
    ap.add_argument("--policy-weight", type=float, default=1.0)
    ap.add_argument("--eval-every", type=float, default=90, help="secondes entre deux évaluations")
    ap.add_argument("--resume", default=None)
    a = ap.parse_args()

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Appareil : {dev}" + (f" ({torch.cuda.get_device_name(0)})" if dev == "cuda" else ""))
    torch.backends.cudnn.benchmark = True
    train = load_npz(DATA_DIR / "train.npz", dev)
    test = load_npz(DATA_DIR / "test.npz", dev)
    print(f"train {len(train['value'])} (écartées {train['n_dropped']}), test {len(test['value'])} (écartées {test['n_dropped']})")

    net = BrainNet(a.blocks, a.ch).to(dev)
    if a.resume:
        ck = torch.load(a.resume, map_location=dev, weights_only=False)
        net = BrainNet(**ck["config"]).to(dev)
        net.load_state_dict(ck["model"])
    print(f"paramètres : {sum(p.numel() for p in net.parameters()):,}")
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=a.wd)
    aug = SymAug(dev)

    CK_DIR.mkdir(exist_ok=True)
    log_path = CK_DIR / "log.csv"
    new_log = not log_path.exists() or not a.resume
    logf = open(log_path, "w" if new_log else "a", newline="", encoding="utf-8")
    log = csv.writer(logf)
    if new_log:
        log.writerow(["secondes", "pas", "exemples", "lr", "train_v_loss", "train_p_loss",
                      "test_v_loss", "test_v_acc", "test_p_loss", "test_p_acc"])

    def save(path, extra):
        torch.save({"model": net.state_dict(), "config": net.config, **extra}, path)

    n = len(train["value"])
    budget = a.minutes * 60
    t0 = time.time()
    last_eval = t0
    step = seen = 0
    run_v = run_p = 0.0
    best = math.inf
    perm = torch.randperm(n, device=dev)
    pos = 0
    while True:
        el = time.time() - t0
        if el >= budget:
            break
        frac = el / budget
        lr = a.lr * min(1.0, frac / 0.03) * 0.5 * (1 + math.cos(math.pi * frac))
        for g in opt.param_groups:
            g["lr"] = lr
        if pos + a.bs > n:
            perm = torch.randperm(n, device=dev)
            pos = 0
        idx = perm[pos : pos + a.bs]
        pos += a.bs
        x, mv = aug(train["x"][idx], train["move"][idx])
        y = train["value"][idx]
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=dev == "cuda"):
            v, p = net(x.float())
        lv = F.cross_entropy(v.float(), y)
        has = mv >= 0
        lp = F.cross_entropy(p.float()[has], mv[has]) if has.any() else torch.zeros((), device=dev)
        loss = lv + a.policy_weight * lp
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        step += 1
        seen += a.bs
        run_v = 0.98 * run_v + 0.02 * lv.item() if step > 1 else lv.item()
        run_p = 0.98 * run_p + 0.02 * lp.item() if step > 1 else lp.item()

        if time.time() - last_eval >= a.eval_every or time.time() - t0 >= budget:
            last_eval = time.time()
            m = evaluate(net, test)
            el = time.time() - t0
            print(f"{el / 60:5.1f} min  pas {step:6d}  ({seen / n:.2f} passes)  lr {lr:.2e}  "
                  f"train v {run_v:.3f} p {run_p:.3f} | test v {m['v_loss']:.3f} acc {m['v_acc']:.3f}  "
                  f"p {m['p_loss']:.3f} acc {m['p_acc']:.3f}", flush=True)
            log.writerow([round(el), step, seen, f"{lr:.3e}", f"{run_v:.4f}", f"{run_p:.4f}",
                          f"{m['v_loss']:.4f}", f"{m['v_acc']:.4f}", f"{m['p_loss']:.4f}", f"{m['p_acc']:.4f}"])
            logf.flush()
            save(CK_DIR / "last.pt", {"step": step, "metrics": m})
            score = m["v_loss"] + m["p_loss"]
            if score < best:
                best = score
                save(CK_DIR / "best.pt", {"step": step, "metrics": m})

    m = evaluate(net, test)
    save(CK_DIR / "last.pt", {"step": step, "metrics": m})
    if m["v_loss"] + m["p_loss"] < best:
        save(CK_DIR / "best.pt", {"step": step, "metrics": m})
    print(f"Fin : {step} pas, {seen / n:.2f} passes sur les données, {(time.time() - t0) / 60:.1f} min. Test : {m}")
    logf.close()


if __name__ == "__main__":
    main()
