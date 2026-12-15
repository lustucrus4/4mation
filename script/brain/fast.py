"""
Bot accéléré : réseau exporté en ONNX (onnxruntime, CPU) et recherche MCTS qui évalue
les feuilles par petits lots (perte virtuelle), pour examiner plus de coups par seconde.

  python fast.py --export run/champions/gen_016.pt      -> run/champions/gen_016.onnx
  python fast.py --bench run/champions/gen_016.pt       mesures de vitesse
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np

from mcts import backup, evaluate_nodes, select_leaf

VLOSS = 1.0  # perte virtuelle par chemin en cours d'évaluation


def export_onnx(ck, out=None) -> Path:
    import torch

    from model import load_checkpoint

    out = Path(out or Path(ck).with_suffix(".onnx"))
    net = load_checkpoint(str(ck), "cpu")
    x = torch.zeros(1, 4, 7, 7)
    torch.onnx.export(net, (x,), str(out), input_names=["x"], output_names=["v", "p"],
                      dynamic_axes={"x": {0: "b"}, "v": {0: "b"}, "p": {0: "b"}}, opset_version=17, dynamo=False)
    return out


class OnnxEvaluator:
    """Même interface que mcts.Evaluator : (valeur, logits politique, probabilités valeur)."""

    def __init__(self, path, threads=4):
        import onnxruntime as ort

        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        so.inter_op_num_threads = 1
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.sess = ort.InferenceSession(str(path), so, providers=["CPUExecutionProvider"])

    def __call__(self, x: np.ndarray):
        v, p = self.sess.run(None, {"x": x.astype(np.float32)})
        v = v - v.max(1, keepdims=True)
        pv = np.exp(v)
        pv /= pv.sum(1, keepdims=True)
        return pv[:, 0] - pv[:, 2], p, pv


def run_search_vl(root, sims, ev, oracle, batch=8):
    """MCTS sur une racine, feuilles évaluées par lots de `batch` (perte virtuelle)."""
    if root.terminal:
        return
    if not root.expanded:
        evaluate_nodes([root], ev)
    done = 0
    while done < sims:
        items, seen = [], set()
        for _ in range(min(batch, sims - done)):
            path, leaf = select_leaf(root, oracle)
            done += 1
            if leaf.terminal or leaf.expanded:
                backup(path, leaf.value)
                continue
            if id(leaf) in seen:  # même feuille déjà dans le lot : on s'arrête là
                break
            seen.add(id(leaf))
            for node, i in path:  # perte virtuelle : les sélections suivantes vont ailleurs
                node.Nv[i] += VLOSS
                node.Wv[i] -= VLOSS
            items.append((path, leaf))
        if items:
            evaluate_nodes([leaf for _, leaf in items], ev)
            for path, leaf in items:
                for node, i in path:
                    node.Nv[i] -= VLOSS
                    node.Wv[i] += VLOSS
                backup(path, leaf.value)
    return done


def bench(ck, seconds=3.0):
    import torch

    from mcts import Evaluator, TablebaseOracle, make_root, run_search
    from model import load_checkpoint

    onnx_path = Path(ck).with_suffix(".onnx")
    if not onnx_path.exists():
        export_onnx(ck, onnx_path)
    oracle = TablebaseOracle(None)
    b = np.zeros((7, 7), np.int8)
    p, lm = 1, None
    for m in [24, 25, 17, 18, 32, 31, 16, 10]:
        r, c = divmod(m, 7); b[r, c] = p; lm = (r, c); p = 3 - p
    res = {}
    for threads in (1, 2, 8):
        torch.set_num_threads(threads)
        evs = {"pytorch": Evaluator(load_checkpoint(str(ck), "cpu"), "cpu"), "onnx": OnnxEvaluator(onnx_path, threads)}
        for name, ev in evs.items():
            for batch in (1, 8):
                n, t = 0, time.time()
                while time.time() - t < seconds:
                    root = make_root(b, p, lm, oracle)
                    t1 = time.time()
                    while time.time() - t1 < 1.0:
                        if batch == 1:
                            run_search([root], 16, [ev], oracle)
                            n += 16
                        else:
                            n += run_search_vl(root, 32, ev, oracle, batch)
                res[f"{name} {threads} coeur(s) lot {batch}"] = round(n / (time.time() - t))
                print(f"{name:8s} {threads} coeur(s) lot {batch} : {res[f'{name} {threads} coeur(s) lot {batch}']} simulations/s",
                      flush=True)
    return res


def check(ck, n=2000):
    """Écart entre PyTorch et ONNX sur des positions de la base."""
    import torch

    from dataset import load_npz
    from model import load_checkpoint

    from common import DATA_DIR

    d = load_npz(DATA_DIR / "test.npz", "cpu")
    x = d["x"][:n].float().numpy()
    net = load_checkpoint(str(ck), "cpu")
    with torch.no_grad():
        v, p = net(torch.from_numpy(x))
    ev = OnnxEvaluator(Path(ck).with_suffix(".onnx"), 8)
    _, p2, pv2 = ev(x)
    pv = torch.softmax(v, 1).numpy()
    legal = x[:, 2].reshape(n, -1) > 0.5
    return {"ecart_max_valeur": float(np.abs(pv - pv2).max()),
            "ecart_max_politique": float(np.abs(np.where(legal, p.numpy() - p2, 0)).max()),
            "meme_meilleur_coup": float((p.numpy().argmax(1) == p2.argmax(1)).mean())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export")
    ap.add_argument("--bench")
    ap.add_argument("--check")
    a = ap.parse_args()
    if a.export:
        print(export_onnx(a.export))
    if a.check:
        print(check(a.check))
    if a.bench:
        bench(a.bench)


if __name__ == "__main__":
    main()
