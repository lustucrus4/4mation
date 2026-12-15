"""Essai : les tournois depuis des positions équilibrées départagent-ils mieux que les ouvertures au hasard ?"""
import json
import sys

import numpy as np

from arena import play_match
from balanced import openings, starts
from mcts import Evaluator, TablebaseOracle
from model import load_checkpoint


def ev(p):
    return Evaluator(load_checkpoint(p, "cuda"), "cuda")


def cert_starts(n):
    out = []
    for seq in openings(n, np.random.default_rng(1)):
        b = np.zeros((7, 7), np.int8)
        for k, m in enumerate(seq):
            b[divmod(m, 7)] = 1 + k % 2
        out.append((b, 1 + len(seq) % 2, divmod(seq[-1], 7)))
    return out


ref = ev("run/champions/gen_016.pt")
res = {}
for c in sys.argv[1:]:
    e = ev(c)
    for mode in ("hasard", "milieu", "livre"):
        st = {"hasard": None, "milieu": starts(200, np.random.default_rng(2)), "livre": cert_starts(65)}[mode]
        r = play_match(e, ref, 400, 300, TablebaseOracle(None), np.random.default_rng(3), starts=st)
        res[f"{c} {mode}"] = r
        print(c, mode, json.dumps(r), flush=True)
json.dump(res, open("run/results/balanced_test.json", "w"), indent=1)
