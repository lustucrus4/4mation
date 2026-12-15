"""
Tournoi de vérification : un cerveau contre TOUTES les anciennes générations de champions
et contre les 6 niveaux de bots du site (lancés EN LOCAL, même code que le site, base en
lecture seule ; rien n'est appelé en ligne).

Les cerveaux jouent à 1 s par coup (ONNX, CPU), fin exacte dès 16 cases vides, SANS les
livres de preuves et de non-perte : avec les livres, les ouvertures sont jouées par cœur des
deux côtés et le résultat ne dit plus rien du réseau. Les 2 premiers coups sont tirés au
hasard (coups légaux) et chaque ouverture est jouée deux fois, couleurs inversées.

  python gauntlet.py --ck run/champions/gen_016.pt --out run/results/gauntlet_gen016.json
"""

from __future__ import annotations

import argparse
import json
import math
import time
from multiprocessing import get_context
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CHAMPIONS = HERE / "run" / "champions"
_W = {}


def gen_of(p):
    return int(Path(p).stem.split("_")[1])


def _brain(ck, threads, t, tmax):
    from fast import OnnxEvaluator, export_onnx
    from player import BrainPlayer

    op = Path(ck).with_suffix(".onnx")
    if not op.exists() or op.stat().st_mtime < Path(ck).stat().st_mtime:
        export_onnx(ck, op)
    return BrainPlayer(OnnxEvaluator(op, threads), _W["oracle"], solve_max=16, time_target=t, time_max=tmax)


def _init(ck, threads, t, tmax):
    import torch

    from mcts import TablebaseOracle

    torch.set_num_threads(threads)
    _W.update(ck=ck, threads=threads, t=t, tmax=tmax, oracle=TablebaseOracle(None), opp={})
    _W["me"] = _brain(ck, threads, t, tmax)


def _opponent(name):
    if name not in _W["opp"]:
        if name.startswith("level_"):
            if "reg" not in _W:
                from level6_match import load_level6

                _W["reg"] = load_level6()
            _W["opp"][name] = ("site", name)
        else:
            _W["opp"][name] = ("brain", _brain(str(CHAMPIONS / f"{name}.pt"), _W["threads"], _W["t"], _W["tmax"]))
    return _W["opp"][name]


def _play(task):
    """task = (adversaire, graine, nombre d'ouvertures) -> résultats (2 parties par ouverture)."""
    import level6_match  # noqa: F401  (ajoute le dépôt au chemin)

    from common import is_win, legal_mask

    name, seed, n_open = task
    kind, opp = _opponent(name)
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_open):
        b0 = np.zeros((7, 7), np.int8)
        m1 = int(rng.integers(49))
        b0[divmod(m1, 7)] = 1
        leg = np.flatnonzero(legal_mask(b0, 2, divmod(m1, 7)))
        opening = [m1, int(rng.choice(leg))]
        for me_x in (True, False):
            eng = None
            if kind == "site":
                from game.game_engine import GameEngine

                eng = GameEngine()
                eng.reset()
            board = np.zeros((7, 7), np.int8)
            player, lm, winner = 1, None, None
            k = 0
            while winner is None:
                if k < 2:
                    mv = opening[k]
                elif (player == 1) == me_x:
                    mv = _W["me"].move(board, player, lm, rng)
                elif kind == "brain":
                    mv = opp.move(board, player, lm, rng)
                else:
                    m = _W["reg"].choose_move(opp, eng)
                    if m is None:
                        winner = 0
                        break
                    mv = int(m[0]) * 7 + int(m[1])
                k += 1
                r, c = divmod(int(mv), 7)
                if eng is not None:
                    eng.step((r, c))
                board[r, c] = player
                if is_win(board, r, c):
                    winner = player
                    break
                lm = (r, c)
                player = 3 - player
                if not (board == 0).any() or not legal_mask(board, player, lm).any():
                    winner = 0
            mine = 1 if me_x else 2
            out.append({"x": me_x, "r": "nulle" if winner == 0 else ("victoire" if winner == mine else "defaite"),
                        "ouverture": opening})
    return task, out


def summarize(games):
    v = sum(g["r"] == "victoire" for g in games)
    n = sum(g["r"] == "nulle" for g in games)
    d = sum(g["r"] == "defaite" for g in games)
    tot = max(1, v + n + d)
    s = (v + 0.5 * n) / tot
    var = (v * (1 - s) ** 2 + n * (0.5 - s) ** 2 + d * s ** 2) / tot
    return {"parties": v + n + d, "victoire": v, "nulle": n, "defaite": d, "score": round(s, 4),
            "ecart_type": round(math.sqrt(var / tot), 4)}


def opponents(ck, games_gen=40, games_bot=20, extra_recent=20, extra_l6=20):
    g = gen_of(ck) if Path(ck).parent.resolve() == CHAMPIONS.resolve() else 10 ** 6
    gens = sorted(gen_of(p) for p in CHAMPIONS.glob("gen_*.pt") if gen_of(p) < g)
    recent = set(gens[-3:])
    opp = [(f"gen_{x:03d}", games_gen + (extra_recent if x in recent else 0)) for x in gens]
    opp += [(f"level_{k}", games_bot + (extra_l6 if k == 6 else 0)) for k in range(1, 7)]
    return opp


def run(ck, out, procs=4, threads=2, t=1.0, tmax=2.0, chunk=5, log=print, baseline=None, **kw):
    opp = opponents(ck, **kw)
    tasks, seed = [], 0
    for name, n in opp:
        n_open = max(1, n // 2)
        for i in range(0, n_open, chunk):
            seed += 1
            tasks.append((name, 1000 + seed, min(chunk, n_open - i)))
    tasks.sort(key=lambda x: x[0].startswith("gen"))  # bots du site d'abord (un seul chargement du moteur)
    t0 = time.time()
    res = {name: [] for name, _ in opp}
    # Reprise après coupure : chaque lot joué est écrit au fur et à mesure.
    part = Path(out).with_suffix(".partiel.jsonl")
    tag = f"{Path(ck).resolve()}|{Path(ck).stat().st_mtime_ns}|{t}|{tmax}"
    done = set()
    if part.exists():
        for line in part.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue  # ligne coupée par un arrêt brutal
            key = tuple(d["lot"])
            if d["tag"] == tag and key in set(tasks) and key not in done:
                done.add(key)
                res[key[0]] += d["parties"]
        tasks = [x for x in tasks if x not in done]
        log(f"Reprise du tournoi : {len(done)} lots déjà joués")
    ctx = get_context("spawn")
    log(f"Tournoi de vérification : {Path(ck).stem} contre {len(opp)} adversaires, "
        f"{sum(n // 2 * 2 for _, n in opp)} parties, {procs} processus")
    with ctx.Pool(procs, initializer=_init, initargs=(str(ck), threads, t, tmax)) as pool:
        for k, (task, games) in enumerate(pool.imap_unordered(_play, tasks)):
            res[task[0]] += games
            with open(part, "a", encoding="utf-8") as f:
                f.write(json.dumps({"tag": tag, "lot": list(task), "parties": games}) + "\n")
            if (k + 1) % 10 == 0:
                log(f"  {k + 1}/{len(tasks)} lots joués ({(time.time() - t0) / 60:.0f} min)")
    table = {name: summarize(gs) for name, gs in res.items()}
    weak = verdict(table, baseline)
    report = {"ck": str(ck), "minutes": round((time.time() - t0) / 60, 1), "adversaires": table,
              "faiblesses": weak, "ok": not weak}
    Path(out).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    return report


def verdict(table, baseline=None):
    """Faiblesses : score < 50 % contre une ancienne génération (marge d'un écart-type) ;
    contre un bot du site, score nettement sous celui du champion de référence."""
    weak = []
    base = (baseline or {}).get("adversaires", {})
    for name, r in table.items():
        if name.startswith("gen_"):
            if r["score"] + max(r["ecart_type"], 0.03) < 0.5:
                weak.append(f"{name} : {r['score']:.0%}")
        else:
            ref = base.get(name, {}).get("score")
            if ref is not None and r["score"] < ref - max(2 * r["ecart_type"], 0.05):
                weak.append(f"{name} : {r['score']:.0%} (référence {ref:.0%})")
            elif ref is None and name != "level_6" and r["score"] < 0.75:
                weak.append(f"{name} : {r['score']:.0%}")
    return weak


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ck", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--games-gen", type=int, default=40)
    ap.add_argument("--games-bot", type=int, default=20)
    ap.add_argument("--baseline", default=None)
    a = ap.parse_args()
    base = json.loads(Path(a.baseline).read_text(encoding="utf-8")) if a.baseline else None
    r = run(a.ck, a.out, a.procs, a.threads, games_gen=a.games_gen, games_bot=a.games_bot, baseline=base)
    for name, s in r["adversaires"].items():
        print(f"{name:10s} {s['score']:.3f}  ({s['victoire']} V / {s['nulle']} N / {s['defaite']} D)")
    print("minutes", r["minutes"], "faiblesses", r["faiblesses"])


if __name__ == "__main__":
    main()
