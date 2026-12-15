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

RAM_PAUSE_MB = 6000        # en dessous : pause (rien de nouveau n'est lancé)
LOW_RAM_PROCESS = "4mation-local.exe"  # calcul de la base : tant qu'il tourne, mode économe


def free_ram_mb() -> float:
    import ctypes

    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = MS()
    m.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPhys / 2**20


def process_running(name: str) -> bool:
    """Liste des processus par l'API Windows (Toolhelp32), lecture seule."""
    import ctypes
    from ctypes import wintypes

    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]
    k = ctypes.windll.kernel32
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k.CreateToolhelp32Snapshot(0x2, 0)
    if snap in (None, wintypes.HANDLE(-1).value):
        return True
    try:
        e = PE()
        e.dwSize = ctypes.sizeof(PE)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() == name.lower():
                return True
            ok = k.Process32NextW(snap, ctypes.byref(e))
        return False
    finally:
        k.CloseHandle(snap)


def base_calc_running() -> bool:
    try:
        return process_running(LOW_RAM_PROCESS)
    except Exception:
        return True  # dans le doute : économe
PY = sys.executable

FULL = dict(workers=4, games_per_iter=1536, batch=128, sims=400, window=1_500_000, steps=6000,
            arena_games=400, arena_sims=300, promote=0.55, max_acc_drop=0.005, max_juste_drop=0.005,
            l6_every_gen=3, l6_every_hours=12.0, l6_games=200, l6_sims=400, n_juste=3000, iters=0,
            solver_leaf=10, solver_root=14, arena_solver_root=16, solve_max=16, proofs=True,
            big=dict(blocks=10, ch=128), distill_steps=30000, distill_window=3_000_000, labelers=2,
            tb2_first_steps=20000)
# Mode professeur : un gros réseau (lent) joue l'auto-jeu ; l'élève (taille de jeu) en est distillé.
PROF = dict(prof=dict(blocks=15, ch=192), prof_init_steps=30000, prof_steps=6000, kd_steps=8000, kd_weight=0.5,
            juge_games=0, juge_ref="gen_016.pt", gauntlet=True, gauntlet_procs=6,
            promote=0.525)  # marge d'erreur mesurée ~1,5 point (parties appariées) ; le tournoi de vérification reste obligatoire
LOW = dict(workers=2, labelers=1, distill_window=1_500_000, l6_defer=True)  # pendant le calcul de la base
TEST = dict(workers=2, games_per_iter=32, batch=16, sims=50, window=600_000, steps=300,
            arena_games=20, arena_sims=50, promote=0.55, max_acc_drop=0.005, max_juste_drop=0.005,
            l6_every_gen=1, l6_every_hours=0.0, l6_games=2, l6_sims=50, n_juste=500, iters=1,
            solver_leaf=10, solver_root=14, arena_solver_root=16, solve_max=16, proofs=True,
            big=dict(blocks=10, ch=128), distill_steps=300, distill_window=3_000_000, labelers=1,
            tb2_first_steps=300)


class Loop:
    def __init__(self, root: Path, cfg: dict, hours: float = 0.0):
        self.hours = hours
        self.root = root
        self.cfg = cfg
        self.base_cfg = dict(cfg)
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
            "classement_elo": st.get("elo"),
            "sans_aide": st.get("sans_aide", {}),
        }
        self.status_path.write_text(json.dumps(status, indent=1, ensure_ascii=False), encoding="utf-8")

    # ------------------------------------------------------------ RAM
    def apply_ram_mode(self):
        low = base_calc_running()
        if low != getattr(self, "_low", None):
            self._low = low
            self.cfg = {**self.base_cfg, **(LOW if low else {})}
            self.log("Mode économe en RAM (calcul de la base en cours) : 2 processus d'auto-jeu, 1 étiqueteur, "
                     "matchs niveau 6 reportés" if low else "Calcul de la base terminé : réglages normaux")
        if low and hasattr(self, "labelers") and len(self.labelers) > self.cfg["labelers"]:
            for p in self.labelers[self.cfg["labelers"]:]:
                if p is not None and p.poll() is None:
                    p.terminate()
            self.labelers = self.labelers[: self.cfg["labelers"]]

    def wait_ram(self):
        """Pause tant que la RAM libre est sous RAM_PAUSE_MB (les étiqueteurs sont arrêtés)."""
        if free_ram_mb() >= RAM_PAUSE_MB:
            return
        self.log(f"RAM libre {free_ram_mb():.0f} Mo < {RAM_PAUSE_MB} Mo : pause")
        while free_ram_mb() < RAM_PAUSE_MB + 500:
            for p in getattr(self, "labelers", []):
                if p is not None and p.poll() is None:
                    p.terminate()
            time.sleep(30)
        self.log(f"RAM libre {free_ram_mb():.0f} Mo : reprise")

    # ------------------------------------------------------------ étapes
    def selfplay(self, it):
        c = self.cfg
        out = self.root / "selfplay" / f"iter_{it:03d}"
        ck_jeu = str(self.state.get("prof_ck") or self.champion_ck())
        n_var = c.get("varied_games", 0)  # parties contre adversaires variés (moitié anciennes générations, moitié site)
        per = (c["games_per_iter"] - n_var) // c["workers"]
        procs = []
        logs = []
        self.wait_ram()
        for w in range(c["workers"]):
            lf = open(out.parent / f"iter_{it:03d}_w{w}.log", "a", encoding="utf-8")
            logs.append(lf)
            procs.append(subprocess.Popen(
                [PY, str(HERE / "selfplay.py"), "--ck", ck_jeu, "--games", str(per),
                 "--batch", str(c["batch"]), "--sims", str(c["sims"]), "--out", str(out),
                 "--tag", f"w{w}", "--seed", str(it * 1000 + w),
                 "--solver-leaf", str(c.get("solver_leaf", 0)), "--solver-root", str(c.get("solver_root", 0))],
                cwd=str(HERE), stdout=lf, stderr=subprocess.STDOUT))
        var_procs = []
        for j, kind in enumerate(("gens", "site") if n_var else ()):
            lf = open(out.parent / f"iter_{it:03d}_varied_{kind}.log", "a", encoding="utf-8")
            logs.append(lf)
            var_procs.append(subprocess.Popen(
                [PY, "-u", str(HERE / "varied.py"), "--ck", ck_jeu, "--kind", kind, "--games", str(n_var // 2),
                 "--batch", "32", "--sims", str(c["sims"]), "--out", str(out),
                 "--tag", f"varied_{kind}", "--seed", str(it * 1000 + 100 + j)],
                cwd=str(HERE), stdout=lf, stderr=subprocess.STDOUT))
        while any(p.poll() is None for p in procs):
            self.check_level6()
            time.sleep(10)
        # adversaires variés : 15 min de plus au maximum ; un échec ici n'arrête pas la boucle
        t_fin = time.time() + 900
        while any(p.poll() is None for p in var_procs) and time.time() < t_fin:
            time.sleep(10)
        for p in var_procs:
            if p.poll() is None:
                p.terminate()
            elif p.returncode != 0:
                self.log(f"[itération {it}] adversaires variés : un processus a échoué (code {p.returncode}), on continue")
        for lf in logs:
            lf.close()
        bad = [p.returncode for p in procs if p.returncode != 0]
        if bad:
            raise RuntimeError(f"auto-jeu : un processus a échoué (codes {bad}), voir {out.parent}")
        n_pos = sum(len(np.load(f)["value"]) for f in out.glob("*.npz") if not f.name.endswith(".tmp.npz"))
        for kind in (("gens", "site") if n_var else ()):
            tail = [x for x in (out.parent / f"iter_{it:03d}_varied_{kind}.log").read_text(encoding="utf-8").splitlines()
                    if x.startswith("{")]
            tot = {}
            for x in tail:
                for opp, r in json.loads(x)["V/N/D"].items():
                    t = tot.setdefault(opp, [0, 0, 0])
                    for q in r.values():
                        for i in range(3):
                            t[i] += q[i]
            self.log(f"[itération {it}] adversaires variés ({kind}), V/N/D du professeur : "
                     + " ; ".join(f"{k} {v[0]}/{v[1]}/{v[2]}" for k, v in sorted(tot.items())))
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
            self.labelers = []
        self.labelers += [None] * (n - len(self.labelers))
        if free_ram_mb() < RAM_PAUSE_MB + 1500:
            return
        for k in range(n):
            p = self.labelers[k]
            if p is None or p.poll() is not None:
                lf = open(self.root / "results" / f"label_exact_{k}.log", "a", encoding="utf-8")
                self.labelers[k] = subprocess.Popen(
                    [PY, "-u", str(HERE / "label_exact.py"), "--root", str(self.root), "--lo", "15", "--hi", "20",
                     "--max-nodes", "3000000", "--shard", str(k), "--shards", str(n)],
                    cwd=str(HERE), stdout=lf, stderr=subprocess.STDOUT)

    def evaluate_champion(self, g):
        """Nouveau champion : séries Elo contre d'anciens champions et test de jeu sans aide."""
        st = self.state
        try:
            import elo

            for opp in elo.opponents_for(g, self.root / "champions"):
                elo.series(self.champion_ck(), opp, n_games=100, sims=200, dev=self.dev, log=self.log)
            rt = elo.ratings()
            st["elo"] = {str(k): v for k, v in sorted(rt.items(), key=lambda kv: -kv[1])}
            self.log(f"Classement Elo : {elo.table(rt)}")
        except Exception as e:  # une mesure ratée ne doit pas arrêter la boucle
            self.log(f"Elo : échec ({e})")
        try:
            import eval_pure

            if eval_pure.PATH.exists():
                r = {f"sims_{n}": eval_pure.evaluate(self.champion_ck(), sims=n, dev=self.dev) for n in (50, 400)}
                st.setdefault("sans_aide", {})[str(g)] = r
                self.log(f"Jeu sans aide (génération {g}) : {r}")
        except Exception as e:
            self.log(f"Jeu sans aide : échec ({e})")
        ref = self.root / "champions" / self.cfg.get("juge_ref", "gen_016.pt")
        if self.cfg.get("juge_games") and ref.exists() and ref != self.champion_ck():
            out = self.root / "results" / f"juge_gen{g:03d}.json"
            self.log(f"Juge : génération {g} à 1 s contre {ref.stem} à 1 s ({self.cfg['juge_games']} parties)")
            try:
                with open(self.root / "results" / f"juge_gen{g:03d}.log", "a", encoding="utf-8") as lf:
                    subprocess.run([PY, "-u", str(HERE / "time_test.py"), "--ck", str(self.champion_ck()), "--onnx",
                                    "--opp", "time", "--opp-ck", str(ref), "--opp-onnx", "--threads", "4",
                                    "--games", str(self.cfg["juge_games"]), "--out", str(out)],
                                   cwd=str(HERE), stdout=lf, stderr=subprocess.STDOUT, timeout=4 * 3600)
                r = json.loads(out.read_text(encoding="utf-8"))
                st.setdefault("juge", {})[str(g)] = {"score": r["score"], **r["bot_au_temps"]}
                self.log(f"Juge (génération {g} contre {ref.stem}, 1 s chacun) : score {r['score']} {r['bot_au_temps']}")
            except Exception as e:
                self.log(f"Juge : échec ({e})")
        self.save()

    def gauntlet(self, cand, it):
        """Tournoi de vérification avant promotion : toutes les anciennes générations + bots du site."""
        import gauntlet

        base_files = sorted((self.root / "results").glob("gauntlet_gen*.json"))
        base = json.loads(base_files[-1].read_text(encoding="utf-8")) if base_files else None
        out = self.root / "results" / f"gauntlet_cand_{it:03d}.json"
        try:
            r = gauntlet.run(cand, out, procs=self.cfg.get("gauntlet_procs", 3), threads=2, log=self.log, baseline=base)
        except Exception as e:
            self.log(f"[itération {it}] tournoi de vérification : échec ({e}) -> candidat refusé par prudence")
            return False, [f"échec du tournoi ({e})"]
        tab = " ; ".join(f"{k} {v['score']:.0%}" for k, v in r["adversaires"].items())
        self.log(f"[itération {it}] tournoi de vérification ({r['minutes']} min) : {tab}")
        if r["faiblesses"]:
            self.log(f"[itération {it}] !!! faiblesses : {', '.join(r['faiblesses'])}")
            return False, r["faiblesses"]
        shutil.copy(out, self.root / "results" / f"gauntlet_gen{self.state['generation'] + 1:03d}.json")
        return True, None

    def launch_level6(self, ck, name):
        if self.l6_proc is not None and self.l6_proc.poll() is None:
            self.log("Match niveau 6 déjà en cours : celui du candidat attendra")
            st = self.state
            st["dernier_l6_gen"] = None  # relancé au prochain contrôle (pour le champion)
            return
        self._l6_out = str(self.root / "results" / f"level6_{name}.json")
        self.log(f"Match contre le niveau 6 local lancé ({name}, {self.cfg['l6_games']} parties)")
        lf = open(self.root / "results" / f"level6_{name}.log", "a", encoding="utf-8")
        self.l6_proc = subprocess.Popen(
            [PY, str(HERE / "level6_match.py"), "--ck", str(ck), "--games", str(self.cfg["l6_games"]),
             "--sims", str(self.cfg["l6_sims"]), "--out", self._l6_out, "--seed", "0",
             "--solver-leaf", str(self.cfg.get("solver_leaf", 0)), "--solver-root", str(self.cfg.get("solver_root", 0)),
             "--solve-max", str(self.cfg.get("solve_max", 0)),
             "--time", "1.0", "--time-max", "2.0", "--device", "cpu", "--threads", "4"] + (["--proofs"] if self.cfg.get("proofs") else []),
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
                if d.get("fautes_theorie") is not None:
                    self.log(f"  exploitation des erreurs du niveau 6 : {d.get('score_exploitation')} ; "
                             f"X sur ouvertures nulles {d.get('X_ouvertures_nulles')} ; "
                             f"O sur ouvertures gagnantes pour X {d.get('O_ouvertures_gagnantes_X')}")
                    if d["fautes_theorie"]:
                        self.log(f"  !!! ALERTE RÉGRESSION : {d['fautes_theorie']} faute(s) de théorie "
                                 f"(X sur ouvertures gagnantes {d.get('X_ouvertures_gagnantes_X')}, "
                                 f"X sur ouvertures nulles {d.get('X_ouvertures_nulles')}, "
                                 f"O sur ouvertures nulles {d.get('O_ouvertures_nulles')})")
                    else:
                        self.log("  aucune faute de théorie (gains prouvés convertis, nulles prouvées tenues)")
            else:
                self.log("Match niveau 6 : pas de résultat (processus arrêté ?)")
            self.l6_proc = None
            self.save()
            return
        g = st["generation"]
        last = st["dernier_l6_gen"]
        due_time = time.time() - st["dernier_l6_temps"] >= self.cfg["l6_every_hours"] * 3600
        due = last is None or g - last >= self.cfg["l6_every_gen"] or (due_time and g != last)
        if not due or self.cfg.get("l6_defer") or free_ram_mb() < RAM_PAUSE_MB + 3000:
            return
        self._l6_out = str(self.root / "results" / f"level6_gen_{g:03d}.json")
        self.log(f"Match contre le niveau 6 local lancé en arrière-plan (génération {g}, {self.cfg['l6_games']} parties)")
        lf = open(self.root / "results" / f"level6_gen_{g:03d}.log", "a", encoding="utf-8")
        self.l6_proc = subprocess.Popen(
            [PY, str(HERE / "level6_match.py"), "--ck", str(self.champion_ck()), "--games", str(self.cfg["l6_games"]),
             "--sims", str(self.cfg["l6_sims"]), "--out", self._l6_out, "--seed", str(g),
             "--solver-leaf", str(self.cfg.get("solver_leaf", 0)), "--solver-root", str(self.cfg.get("solver_root", 0)),
             "--solve-max", str(self.cfg.get("solve_max", 0)),
             "--time", "1.0", "--time-max", "2.0", "--device", "cpu", "--threads", "4"] + (["--proofs"] if self.cfg.get("proofs") else []),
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
            # pas de nouveau tour s'il ne peut pas finir vers l'heure demandée (10 min de marge)
            recent = [h["duree_min"] for h in st["historique"][-3:] if h.get("duree_min")]
            est = max(0.0, (sorted(recent)[len(recent) // 2] if recent else 0.0) - 10) * 60
            if self.hours and time.time() - t_start + est >= self.hours * 3600 and st["phase"] == "selfplay":
                self.log(f"Durée demandée atteinte ({self.hours} h) : arrêt propre, état sauvegardé.")
                if self.l6_proc is not None and self.l6_proc.poll() is None:
                    self.l6_proc.terminate()
                    self.log("Match niveau 6 en cours arrêté (résultats partiels gardés dans results/).")
                    self.l6_proc = None
                for p in getattr(self, "labelers", []):
                    if p is not None and p.poll() is None:
                        p.terminate()
                break
            self.apply_ram_mode()
            c = self.cfg
            self.wait_ram()
            it = st["iteration"]
            t0 = st.get("debut_iteration") or time.time()
            st["debut_iteration"] = t0
            self.check_level6()
            if st["phase"] == "selfplay" and c.get("prof") and not st.get("prof_ck"):
                from kd import train_kd

                (self.root / "prof").mkdir(exist_ok=True)
                pk = self.root / "prof" / f"prof_{it:03d}_init.pt"
                self.log(f"Création du professeur {c['prof']} par distillation du champion "
                         f"(génération {st['generation']}, {c['prof_init_steps']} pas, toutes les données)")
                info = train_kd(self.champion_ck(), self.selfplay_files(), pk, fresh_config=c["prof"],
                                steps=c["prof_init_steps"], lr=1e-3, window=c["distill_window"],
                                kd_weight=c["kd_weight"], device=self.dev, log=self.log)
                st["prof_ck"] = str(pk)
                st["prof_info"] = info
                self.log(f"Professeur prêt en {info['secondes'] / 60:.0f} min : {self.metrics(pk)}")
                self.save()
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
                self.apply_ram_mode()
                c = self.cfg
                self.wait_ram()
                self.log(f"[itération {it}] entraînement du challenger")
                from trainer import train_challenger

                big = c.get("big")
                if c.get("prof") and st.get("prof_ck"):
                    from kd import train_kd

                    pk = self.root / "prof" / f"prof_{it:03d}.pt"
                    self.log(f"[itération {it}] entraînement du professeur sur les nouvelles parties")
                    pinfo = train_challenger(st["prof_ck"], self.selfplay_files(), pk, steps=c["prof_steps"],
                                             window=c["window"], device=self.dev, log=self.log)
                    st["prof_ck"] = str(pk)
                    self.log(f"[itération {it}] distillation professeur -> élève ({c['kd_steps']} pas)")
                    info = train_kd(pk, self.selfplay_files(), cand, init_ck=self.champion_ck(), steps=c["kd_steps"],
                                    window=c["window"], kd_weight=c["kd_weight"], device=self.dev, log=self.log)
                    info["professeur"] = pinfo
                    st["candidat_gros"] = False
                elif big and not st.get("big_adopted"):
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
                elif c.get("tb2_first_steps") and not st.get("tb2_debut") and (HERE / "data" / "tb2" / "meta.json").exists():
                    n = c["tb2_first_steps"]
                    self.log(f"[itération {it}] premier challenger sur le grand échantillon de la base ({n} pas)")
                    info = train_challenger(self.champion_ck(), self.selfplay_files(), cand, steps=n, min_steps=n,
                                            window=c["window"], device=self.dev, log=self.log)
                    st["candidat_gros"] = False
                    st["candidat_tb2"] = True
                else:
                    info = train_challenger(self.champion_ck(), self.selfplay_files(), cand, steps=c["steps"],
                                            window=c["window"], device=self.dev, log=self.log)
                    st["candidat_gros"] = False
                st["dernier_entrainement"] = info
                st["phase"] = "arena"
                self.save()
            if st["phase"] == "arena":
                self.wait_ram()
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
                weak = None
                if promote and c.get("gauntlet"):
                    promote, weak = self.gauntlet(cand, it)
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
                elif weak:
                    decision = "refusé : faiblesse au tournoi de vérification (" + ", ".join(weak) + ")"
                elif res["score"] >= c["promote"]:
                    decision = "refusé : régression sur la base"
                else:
                    decision = "refusé : score insuffisant"
                self.log(f"[itération {it}] base : {m} (champion {ref}) -> {decision}")
                if st.pop("candidat_tb2", False):
                    st["tb2_debut"] = True
                    keep = self.root / "candidates" / f"tb2_premier_{it:03d}.pt"
                    shutil.copy(cand, keep)
                    if not promote:
                        self.launch_level6(keep, f"tb2_premier_{it:03d}")
                    else:
                        st["dernier_l6_gen"] = None  # match du nouveau champion au prochain contrôle
                if promote:
                    self.evaluate_champion(st["generation"])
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
    ap.add_argument("--selfplay-sims", type=int, default=0, help="simulations par coup en auto-jeu (0 = réglage par défaut)")
    ap.add_argument("--prof", action="store_true", help="mode professeur -> élève")
    ap.add_argument("--varied", type=int, default=0, help="parties par tour contre adversaires variés (0 = aucune)")
    ap.add_argument("--until", default=None, help='heure de fin "AAAA-MM-JJ HH:MM" (remplace --hours)')
    a = ap.parse_args()
    cfg = dict(TEST if a.test else FULL)
    if a.selfplay_sims:
        cfg["sims"] = a.selfplay_sims
    if a.prof:
        cfg.update(PROF)
        if a.test:
            cfg.update(prof_init_steps=200, prof_steps=100, kd_steps=100, juge_games=2)
    cfg["varied_games"] = a.varied
    root = Path(a.root) if a.root else HERE / ("test_run" if a.test else "run")
    hours = a.hours
    if a.until:
        hours = max(0.01, (datetime.strptime(a.until, "%Y-%m-%d %H:%M") - datetime.now()).total_seconds() / 3600)
    Loop(root, cfg, hours).run()


if __name__ == "__main__":
    main()
