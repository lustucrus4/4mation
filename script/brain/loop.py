"""
Boucle d'amélioration du cerveau, sans fin et reprenable après coupure :

  auto-jeu (champion contre lui-même) -> entraînement d'un challenger
  -> tournoi challenger contre champion (>= 55 % pour gagner sa place)
  -> contrôles anti-régression sur la base -> nouveau champion ou non
  -> de temps en temps, match contre le bot niveau 6 local (en arrière-plan).

État sur disque : loop_state.json ; suivi lisible : status.json et journal.log.
Pour arrêter : fermer la fenêtre (les processus d'auto-jeu s'arrêtent avec elle).
Relancer la même commande reprend là où ça s'était arrêté.

  python loop.py                 # vraie boucle
  python loop.py --test          # un tour complet, petite taille, dans test_run/
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
PY = sys.executable

FULL = dict(workers=4, games_per_iter=1536, batch=128, sims=400, window=1_500_000, steps=6000,
            arena_games=400, arena_sims=300, promote=0.55, max_acc_drop=0.005, max_juste_drop=0.005,
            l6_every_gen=5, l6_every_hours=3.0, l6_games=200, l6_sims=400, n_juste=3000, iters=0,
            solver_leaf=10, solver_root=14, arena_solver_root=16, solve_max=16, proofs=True,
            big=dict(blocks=10, ch=128), distill_steps=30000, distill_window=3_000_000, labelers=2)
TEST = dict(workers=2, games_per_iter=32, batch=16, sims=50, window=600_000, steps=300,
            arena_games=20, arena_sims=50, promote=0.55, max_acc_drop=0.005, max_juste_drop=0.005,
            l6_every_gen=1, l6_every_hours=0.0, l6_games=2, l6_sims=50, n_juste=500, iters=1,
            solver_leaf=10, solver_root=14, arena_solver_root=16, solve_max=16, proofs=True,
            big=dict(blocks=10, ch=128), distill_steps=300, distill_window=3_000_000, labelers=1)


class Loop:
    def __init__(self, root: Path, cfg: dict, hours: float = 0.0):
        self.hours = hours
        self.root = root
        self.cfg = cfg
        root.mkdir(parents=True, exist_ok=True)
        (root / "champions").mkdir(exist_ok=True)
        (root / "candidates").mkdir(exist_ok=True)
        (root / "selfplay").mkdir(exist_ok=True)
        (root / "results").mkdir(exist_ok=True)
        self.state_path = root / "loop_state.json"
        self.status_path = root / "status.json"
        self.journal = root / "journal.log"
        self.dev = "cuda" if torch.cuda.is_available() else "cpu"
        self.l6_proc = None
        self.state = self.load_state()

    # ------------------------------------------------------------ état
    def load_state(self):
        if self.state_path.exists():
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        g0 = self.root / "champions" / "gen_000.pt"
        if not g0.exists():
            shutil.copy(HERE / "checkpoints" / "best.pt", g0)
        st = {"generation": 0, "iteration": 0, "phase": "selfplay", "parties_total": 0,
              "historique": [], "level6": [], "dernier_l6_gen": None, "dernier_l6_temps": 0,
              "metriques_champion": None, "debut": datetime.now().isoformat(timespec="seconds")}
        return st

    def save(self):
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.state_path)
        self.write_status()

    def log(self, msg):
        line = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
        print(line, flush=True)
        with open(self.journal, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def champion_ck(self, g=None):
        g = self.state["generation"] if g is None else g
        return self.root / "champions" / f"gen_{g:03d}.pt"

    def write_status(self):
        st = self.state
        hist = st["historique"]
        last = hist[-1] if hist else None
        status = {
            "mis_a_jour": datetime.now().isoformat(timespec="seconds"),
            "generation_champion": st["generation"],
            "iteration": st["iteration"],
            "phase": st["phase"],
            "parties_auto_jeu_total": st["parties_total"],
            "dernier_tournoi": last and last.get("tournoi"),
            "derniere_decision": last and last.get("decision"),
            "duree_derniere_iteration_min": last and last.get("duree_min"),
            "precision_base_champion": st["metriques_champion"],
            "matchs_niveau6": st["level6"][-5:],
        }
        self.status_path.write_text(json.dumps(status, indent=1, ensure_ascii=False), encoding="utf-8")

    # ------------------------------------------------------------ étapes
    def selfplay(self, it):
        c = self.cfg
        out = self.root / "selfplay" / f"iter_{it:03d}"
        per = c["games_per_iter"] // c["workers"]
        procs = []
        logs = []
        for w in range(c["workers"]):
            lf = open(out.parent / f"iter_{it:03d}_w{w}.log", "a", encoding="utf-8")
            logs.append(lf)
            procs.append(subprocess.Popen(
                [PY, str(HERE / "selfplay.py"), "--ck", str(self.champion_ck()), "--games", str(per),
                 "--batch", str(c["batch"]), "--sims", str(c["sims"]), "--out", str(out),
                 "--tag", f"w{w}", "--seed", str(it * 1000 + w),
                 "--solver-leaf", str(c.get("solver_leaf", 0)), "--solver-root", str(c.get("solver_root", 0))],
                cwd=str(HERE), stdout=lf, stderr=subprocess.STDOUT))
        while any(p.poll() is None for p in procs):
            self.check_level6()
            time.sleep(10)
        for lf in logs:
            lf.close()
        bad = [p.returncode for p in procs if p.returncode != 0]
        if bad:
            raise RuntimeError(f"auto-jeu : un processus a échoué (codes {bad}), voir {out.parent}")
        n_pos = sum(len(np.load(f)["value"]) for f in out.glob("*.npz") if not f.name.endswith(".tmp.npz"))
        return per * c["workers"], n_pos

    def selfplay_files(self):
        return [f for f in (self.root / "selfplay").glob("iter_*/*.npz") if not f.name.endswith(".tmp.npz")]

    def metrics(self, ck):
        from checks import quick_metrics
        from model import load_checkpoint

        return quick_metrics(load_checkpoint(ck, self.dev), self.dev, n_juste=self.cfg["n_juste"])

    def arena(self, cand, champ):
        from arena import play_match
        from common import DEFAULT_DB
        from mcts import Evaluator, TablebaseOracle
        from model import load_checkpoint

        ev_a = Evaluator(load_checkpoint(cand, self.dev), self.dev)
        ev_b = Evaluator(load_checkpoint(champ, self.dev), self.dev)
        rng = np.random.default_rng(self.state["iteration"])
        return play_match(ev_a, ev_b, self.cfg["arena_games"], self.cfg["arena_sims"],
                          TablebaseOracle(DEFAULT_DB, solver_leaf_max=self.cfg.get("solver_leaf", 0),
                                          solver_root_max=self.cfg.get("arena_solver_root", self.cfg.get("solver_root", 0))), rng)

    # ------------------------------------------------------------ niveau 6 (arrière-plan)
    def check_labelers(self):
        n = self.cfg.get("labelers", 0)
        if not n:
            return
        if not hasattr(self, "labelers"):
            self.labelers = [None] * n
        for k in range(n):
            p = self.labelers[k]
            if p is None or p.poll() is not None:
                lf = open(self.root / "results" / f"label_exact_{k}.log", "a", encoding="utf-8")
                self.labelers[k] = subprocess.Popen(
                    [PY, "-u", str(HERE / "label_exact.py"), "--root", str(self.root), "--lo", "15", "--hi", "20",
                     "--max-nodes", "3000000", "--shard", str(k), "--shards", str(n)],
                    cwd=str(HERE), stdout=lf, stderr=subprocess.STDOUT)

    def check_level6(self):
        self.check_labelers()
        st = self.state
        if self.l6_proc is not None:
            if self.l6_proc.poll() is None:
                return
            out = Path(self._l6_out)
            if out.exists():
                d = json.loads(out.read_text(encoding="utf-8"))
                d.pop("detail", None)
                st["level6"].append(d)
                self.log(f"Match niveau 6 terminé (génération {d.get('checkpoint')}) : "
                         f"score cerveau {d.get('score_cerveau')} ; avec X {d.get('cerveau_X')} ; avec O {d.get('cerveau_O')}")
            else:
                self.log("Match niveau 6 : pas de résultat (processus arrêté ?)")
            self.l6_proc = None
            self.save()
            return
        g = st["generation"]
        last = st["dernier_l6_gen"]
        due_time = time.time() - st["dernier_l6_temps"] >= self.cfg["l6_every_hours"] * 3600
        due = last is None or g - last >= self.cfg["l6_every_gen"] or (due_time and g != last)
        if not due:
            return
        self._l6_out = str(self.root / "results" / f"level6_gen_{g:03d}.json")
        self.log(f"Match contre le niveau 6 local lancé en arrière-plan (génération {g}, {self.cfg['l6_games']} parties)")
        lf = open(self.root / "results" / f"level6_gen_{g:03d}.log", "a", encoding="utf-8")
        self.l6_proc = subprocess.Popen(
            [PY, str(HERE / "level6_match.py"), "--ck", str(self.champion_ck()), "--games", str(self.cfg["l6_games"]),
             "--sims", str(self.cfg["l6_sims"]), "--out", self._l6_out, "--seed", str(g),
             "--solver-leaf", str(self.cfg.get("solver_leaf", 0)), "--solver-root", str(self.cfg.get("solver_root", 0)),
             "--solve-max", str(self.cfg.get("solve_max", 0))] + (["--proofs"] if self.cfg.get("proofs") else []),
            cwd=str(HERE), stdout=lf, stderr=subprocess.STDOUT)
        st["dernier_l6_gen"] = g
        st["dernier_l6_temps"] = time.time()
        self.save()

    # ------------------------------------------------------------ boucle
    def run(self):
        st, c = self.state, self.cfg
        self.log(f"Démarrage (reprise) : champion génération {st['generation']}, itération {st['iteration']}, phase {st['phase']}")
        if st["metriques_champion"] is None:
            st["metriques_champion"] = self.metrics(self.champion_ck())
            self.log(f"Champion de départ sur la base : {st['metriques_champion']}")
            self.save()
        done_iters = 0
        t_start = time.time()
        while c["iters"] == 0 or done_iters < c["iters"]:
            if self.hours and time.time() - t_start >= self.hours * 3600 and st["phase"] == "selfplay":
                self.log(f"Durée demandée atteinte ({self.hours} h) : arrêt propre, état sauvegardé.")
                if self.l6_proc is not None and self.l6_proc.poll() is None:
                    self.l6_proc.terminate()
                    self.log("Match niveau 6 en cours arrêté (résultats partiels gardés dans results/).")
                    self.l6_proc = None
                for p in getattr(self, "labelers", []):
                    if p is not None and p.poll() is None:
                        p.terminate()
                break
            it = st["iteration"]
            t0 = st.get("debut_iteration") or time.time()
            st["debut_iteration"] = t0
            self.check_level6()
            if st["phase"] == "selfplay":
                self.log(f"[itération {it}] auto-jeu : {c['games_per_iter']} parties, {c['sims']} simulations/coup, {c['workers']} processus")
                ts = time.time()
                n_games, n_pos = self.selfplay(it)
                st["parties_total"] += n_games
                st["dernier_autojeu"] = {"parties": n_games, "positions": n_pos, "minutes": round((time.time() - ts) / 60, 1)}
                self.log(f"[itération {it}] auto-jeu fini : {n_games} parties, {n_pos} positions en {st['dernier_autojeu']['minutes']} min")
                st["phase"] = "train"
                self.save()
            cand = self.root / "candidates" / f"cand_{it:03d}.pt"
            if st["phase"] == "train":
                self.log(f"[itération {it}] entraînement du challenger")
                from trainer import train_challenger

                big = c.get("big")
                if big and not st.get("big_adopted"):
                    if not st.get("big_ck"):
                        self.log(f"[itération {it}] distillation d'un cerveau plus gros {big} "
                                 f"sur {c['distill_window']} positions d'auto-jeu + base + preuves ({c['distill_steps']} pas)")
                        info = train_challenger(self.champion_ck(), self.selfplay_files(), cand, steps=c["distill_steps"],
                                                min_steps=c["distill_steps"], window=c["distill_window"], lr=1e-3,
                                                fresh_config=big, device=self.dev, log=self.log)
                    else:
                        info = train_challenger(self.champion_ck(), self.selfplay_files(), cand, steps=c["steps"],
                                                window=c["window"], init_ck=st["big_ck"], device=self.dev, log=self.log)
                    st["candidat_gros"] = True
                else:
                    info = train_challenger(self.champion_ck(), self.selfplay_files(), cand, steps=c["steps"],
                                            window=c["window"], device=self.dev, log=self.log)
                    st["candidat_gros"] = False
                st["dernier_entrainement"] = info
                st["phase"] = "arena"
                self.save()
            if st["phase"] == "arena":
                self.check_level6()
                self.log(f"[itération {it}] tournoi challenger contre champion ({c['arena_games']} parties)")
                res = self.arena(cand, self.champion_ck())
                self.log(f"[itération {it}] tournoi : score challenger {res['score']} "
                         f"({res['victoires']} V / {res['nulles']} N / {res['defaites']} D)")
                m = self.metrics(cand)
                ref = st["metriques_champion"]
                ok_checks = (m["precision_resultat"] >= ref["precision_resultat"] - c["max_acc_drop"]
                             and m["coup_juste"] >= ref["coup_juste"] - c["max_juste_drop"])
                promote = res["score"] >= c["promote"] and ok_checks
                if st.get("candidat_gros"):
                    if promote:
                        st["big_adopted"] = True
                        self.log(f"[itération {it}] le gros cerveau devient champion")
                    else:
                        st["big_ck"] = str(cand)  # il continue de s'entraîner au tour suivant
                if promote:
                    st["generation"] += 1
                    shutil.copy(cand, self.champion_ck())
                    st["metriques_champion"] = m
                    decision = f"promu : génération {st['generation']}"
                elif res["score"] >= c["promote"]:
                    decision = "refusé : régression sur la base"
                else:
                    decision = "refusé : score insuffisant"
                self.log(f"[itération {it}] base : {m} (champion {ref}) -> {decision}")
                dur = round((time.time() - t0) / 60, 1)
                st["historique"].append({"iteration": it, "tournoi": res, "base": m, "decision": decision,
                                         "generation_apres": st["generation"], "duree_min": dur,
                                         "fin": datetime.now().isoformat(timespec="seconds")})
                st["iteration"] += 1
                st["phase"] = "selfplay"
                st["debut_iteration"] = None
                self.save()
                done_iters += 1
        # mode test : attendre le match niveau 6 éventuel
        while self.l6_proc is not None and c["iters"]:
            self.check_level6()
            time.sleep(5)
        for p in getattr(self, "labelers", []):
            if p is not None and p.poll() is None:
                p.terminate()
        self.log("Fin des itérations demandées.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="un tour complet en petite taille dans test_run/")
    ap.add_argument("--root", default=None)
    ap.add_argument("--hours", type=float, default=0.0, help="durée max (0 = sans fin) ; arrêt à la fin d'une itération")
    ap.add_argument("--until", default=None, help='heure de fin "AAAA-MM-JJ HH:MM" (remplace --hours)')
    a = ap.parse_args()
    cfg = TEST if a.test else FULL
    root = Path(a.root) if a.root else HERE / ("test_run" if a.test else "run")
    hours = a.hours
    if a.until:
        hours = max(0.01, (datetime.strptime(a.until, "%Y-%m-%d %H:%M") - datetime.now()).total_seconds() / 3600)
    Loop(root, cfg, hours).run()


if __name__ == "__main__":
    main()
