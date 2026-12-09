#!/usr/bin/env python3
"""Arbre de preuve d'un gain forcé, vérifiable sans faire confiance au moteur.

Deux commandes :

``build``  construit l'arbre. Le moteur Rust (``4mation-engine``, lancé SANS
           tablebase) ne sert qu'à PROPOSER le coup gagnant de l'attaquant. Toutes
           les règles (coups légaux, victoire, plateau plein) viennent du moteur de
           jeu Python ``script/game/game_logic.py``, qui fait autorité. À chaque nœud
           du défenseur, TOUS ses coups légaux sont explorés.

``verify`` relit le fichier produit et refait la preuve avec les seules règles
           Python, sans lancer le moteur. Si ``verify`` répond OK, le gain est prouvé
           quelle que soit la qualité du moteur : un coup proposé faux ou un coup de
           défense oublié ferait échouer la vérification.

Fichier produit (JSON) : ``{"root": {...}, "attacker": 1, "moves": {clé: [r, c]}}``
où ``clé`` identifie une position où l'attaquant doit jouer (plateau, dernier coup).

    python scripts/prove_tree.py build  --opening 3,3 --out script/solver/proofs/proof_33.json.gz
    python scripts/prove_tree.py verify script/solver/proofs/proof_33.json.gz
"""

from __future__ import annotations

import argparse
import gzip
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "script")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from game.game_logic import GameLogic  # noqa: E402
from game.game_state import GameState  # noqa: E402

N = 7
LOGIC = GameLogic(N, N, 4)
DEFAULT_ENGINE = ROOT / "script" / "solver_rust" / "target" / "release" / (
    "4mation-engine.exe" if sys.platform == "win32" else "4mation-engine"
)

sys.setrecursionlimit(10000)


# --------------------------------------------------------------------------- règles


def key_of(state: GameState) -> str:
    last = state.last_move_position
    cells = "".join(str(int(v)) for v in state.board.flatten())
    tail = "-" if last is None else f"{last[0]}{last[1]}"
    return f"{cells}:{tail}:{state.current_player}"


def legal_moves(state: GameState) -> List[Tuple[int, int]]:
    """Coups légaux selon game_logic.is_valid_action, en testant les 49 cases.

    Contre-vérifiés avec GameState.get_valid_actions (la liste que le site affiche) :
    les deux implémentations Python doivent donner exactement les mêmes coups.
    """
    moves = [
        (r, c)
        for r in range(N)
        for c in range(N)
        if LOGIC.is_valid_action(state, (r, c))
    ]
    listed = {(int(r), int(c)) for r, c in state.get_valid_actions()}
    if set(moves) != listed:
        raise RuntimeError(
            f"règles incohérentes en {key_of(state)} : is_valid_action={sorted(moves)} "
            f"get_valid_actions={sorted(listed)}"
        )
    return moves


def play(state: GameState, mv: Tuple[int, int]) -> GameState:
    child = state.copy()
    if not LOGIC.apply_action(child, mv):
        raise ValueError(f"coup illégal {mv}")
    return child


def start_state(opening: List[Tuple[int, int]]) -> GameState:
    st = GameState(N, N, 2)
    for mv in opening:
        st = play(st, mv)
    return st


# --------------------------------------------------------------------------- moteur


class Engine:
    def __init__(self, path: Path, tt_mb: int, depth: int, time_ms: int) -> None:
        self.proc = subprocess.Popen(
            [str(path), "--tt-mb", str(tt_mb)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self.depth = depth
        self.time_ms = time_ms
        self.queries = 0

    def winning_moves(self, state: GameState) -> List[Tuple[int, int]]:
        """Coups que le moteur annonce gagnants, du plus rapide au plus lent."""
        req = {
            "board": state.board.astype(int).tolist(),
            "current_player": int(state.current_player),
            "last_move": list(state.last_move_position) if state.last_move_position else None,
            "depth": self.depth,
            "time_ms": self.time_ms,
            "exact": False,
            "all_moves": True,
        }
        assert self.proc.stdin and self.proc.stdout
        self.proc.stdin.write(json.dumps(req) + "\n")
        self.proc.stdin.flush()
        resp = json.loads(self.proc.stdout.readline())
        self.queries += 1
        out: List[Tuple[int, int]] = []
        best = resp.get("best_move")
        if best and resp.get("proven") == "gain":
            out.append((int(best[0]), int(best[1])))
        for m in sorted(resp.get("moves", []), key=lambda m: -m.get("score", 0)):
            mv = (int(m["row"]), int(m["col"]))
            if m.get("proven") == "gain" and mv not in out:
                out.append(mv)
        return out

    def close(self) -> None:
        if self.proc.stdin:
            self.proc.stdin.close()
        self.proc.wait(timeout=10)


# --------------------------------------------------------------------------- build


class Builder:
    def __init__(self, engine: Engine, attacker: int) -> None:
        self.engine = engine
        self.attacker = attacker
        self.moves: Dict[str, Tuple[int, int]] = {}
        self.won: Dict[str, bool] = {}
        self.nodes = 0
        self.t0 = time.time()

    def _log(self) -> None:
        if self.nodes % 2000 == 0:
            dt = time.time() - self.t0
            print(
                f"  {self.nodes:>9} nœuds  {len(self.moves):>8} coups d'attaque  "
                f"{self.engine.queries:>8} requêtes moteur  {dt:7.0f} s",
                flush=True,
            )

    def prove(self, st: GameState) -> bool:
        """Vrai si l'attaquant gagne de force depuis st (st non terminale)."""
        k = key_of(st)
        if k in self.won:
            return self.won[k]
        self.nodes += 1
        self._log()
        ok = self._attack(st) if st.current_player == self.attacker else self._defend(st)
        self.won[k] = ok
        return ok

    def _attack(self, st: GameState) -> bool:
        legal = legal_moves(st)
        # Gain immédiat : pas besoin du moteur.
        for mv in legal:
            child = play(st, mv)
            if child.is_terminal and child.winner == self.attacker:
                self.moves[key_of(st)] = mv
                return True
        for mv in self.engine.winning_moves(st):
            if mv not in legal:
                print(f"  ! moteur : coup {mv} illégal en {key_of(st)}", flush=True)
                continue
            child = play(st, mv)
            if child.is_terminal:
                continue  # nulle (plateau plein) : pas un gain
            if self.prove(child):
                self.moves[key_of(st)] = mv
                return True
        return False

    def _defend(self, st: GameState) -> bool:
        legal = legal_moves(st)
        if not legal:
            print(f"  ! aucun coup légal pour le défenseur en {key_of(st)}", flush=True)
            return False
        for mv in legal:
            child = play(st, mv)
            if child.is_terminal:
                return False  # le défenseur gagne ou fait nulle
            if not self.prove(child):
                return False
        return True


# --------------------------------------------------------------------------- verify


def verify(moves: Dict[str, Tuple[int, int]], root: GameState, attacker: int) -> Tuple[bool, int, int]:
    """Refait la preuve avec les seules règles Python. Rend (ok, nœuds, profondeur max)."""
    memo: Dict[str, bool] = {}
    max_ply = 0

    def rec(st: GameState, ply: int) -> bool:
        nonlocal max_ply
        max_ply = max(max_ply, ply)
        k = key_of(st)
        if k in memo:
            return memo[k]
        if st.current_player == attacker:
            mv = moves.get(k)
            if mv is None or tuple(mv) not in legal_moves(st):
                print(f"ÉCHEC : pas de coup valide enregistré en {k}")
                memo[k] = False
                return False
            child = play(st, tuple(mv))
            if child.is_terminal:
                res = child.winner == attacker
                if not res:
                    print(f"ÉCHEC : le coup {mv} en {k} ne gagne pas")
            else:
                res = rec(child, ply + 1)
        else:
            legal = legal_moves(st)
            res = bool(legal)
            if not legal:
                print(f"ÉCHEC : aucun coup légal pour le défenseur en {k}")
            for mv in legal:
                child = play(st, mv)
                if child.is_terminal:
                    print(f"ÉCHEC : la défense {mv} en {k} termine la partie sans perdre")
                    res = False
                    break
                if not rec(child, ply + 1):
                    res = False
                    break
        memo[k] = res
        return res

    ok = rec(root, 0)
    return ok, len(memo), max_ply


def verify_hold(moves: Dict[str, Tuple[int, int]], root: GameState, attacker: int) -> Tuple[bool, int, int]:
    """Preuve de NON-PERTE du défenseur, avec les seules règles Python.

    Aux positions du défenseur, le coup enregistré doit être légal ; aux positions
    de l'attaquant, TOUS ses coups légaux sont suivis. Chaque branche doit finir
    par une nulle (plateau plein) ou un alignement du défenseur. Une position sans
    coup légal (cas que les règles ne tranchent pas) fait échouer la preuve.
    """
    defender = 3 - attacker
    memo: Dict[str, bool] = {}
    max_ply = 0

    def rec(st: GameState, ply: int) -> bool:
        nonlocal max_ply
        max_ply = max(max_ply, ply)
        k = key_of(st)
        if k in memo:
            return memo[k]
        legal = legal_moves(st)
        if not legal:
            print(f"ÉCHEC : aucun coup légal en {k}")
            memo[k] = False
            return False
        if st.current_player == defender:
            mv = moves.get(k)
            if mv is None or tuple(mv) not in legal:
                print(f"ÉCHEC : pas de coup de défense valide enregistré en {k}")
                memo[k] = False
                return False
            child = play(st, tuple(mv))
            if child.is_terminal:
                res = child.winner in (0, defender)
                if not res:
                    print(f"ÉCHEC : le coup {mv} en {k} perd")
            else:
                res = rec(child, ply + 1)
        else:
            res = True
            for mv in legal:
                child = play(st, mv)
                if child.is_terminal:
                    if child.winner == attacker:
                        print(f"ÉCHEC : l'attaquant gagne par {mv} en {k}")
                        res = False
                        break
                    continue  # nulle
                if not rec(child, ply + 1):
                    res = False
                    break
        memo[k] = res
        return res

    ok = rec(root, 0)
    return ok, len(memo), max_ply


# --------------------------------------------------------------------------- CLI


def write_json(path: Path, data: dict) -> None:
    raw = json.dumps(data, separators=(",", ":")).encode("utf-8")
    path.write_bytes(gzip.compress(raw) if path.suffix == ".gz" else raw)


def read_json(path: Path) -> dict:
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def parse_opening(text: str) -> List[Tuple[int, int]]:
    out = []
    for part in text.split():
        r, c = part.split(",")
        out.append((int(r), int(c)))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--opening", default="3,3", help='coups joués, ex. "3,3" ou "3,3 3,2"')
    b.add_argument("--out", required=True)
    b.add_argument("--engine", default=str(DEFAULT_ENGINE))
    b.add_argument("--tt-mb", type=int, default=2048)
    b.add_argument("--depth", type=int, default=80)
    b.add_argument("--time-ms", type=int, default=600000)
    v = sub.add_parser("verify")
    v.add_argument("file")
    args = ap.parse_args()

    if args.cmd == "build":
        opening = parse_opening(args.opening)
        root = start_state(opening)
        # L'attaquant est le joueur qui vient de jouer le dernier coup de l'ouverture.
        attacker = 3 - root.current_player if opening else root.current_player
        eng = Engine(Path(args.engine), args.tt_mb, args.depth, args.time_ms)
        bld = Builder(eng, attacker)
        t0 = time.time()
        ok = bld.prove(root)
        eng.close()
        data = {
            "root": {"opening": opening, "attacker": attacker},
            "attacker": attacker,
            "proven": ok,
            "nodes": bld.nodes,
            "seconds": round(time.time() - t0, 1),
            "moves": {k: list(mv) for k, mv in bld.moves.items()},
        }
        write_json(Path(args.out), data)
        print(f"build : {'PROUVÉ' if ok else 'NON PROUVÉ'} — {bld.nodes} nœuds, "
              f"{len(bld.moves)} coups d'attaque, {data['seconds']} s -> {args.out}")
        return 0 if ok else 2

    data = read_json(Path(args.file))
    opening = [tuple(m) for m in data["root"]["opening"]]
    root = start_state(opening)
    moves = {k: tuple(v) for k, v in data["moves"].items()}
    t0 = time.time()
    goal = data.get("goal", "gain")
    if goal == "nonperte":
        ok, nodes, max_ply = verify_hold(moves, root, int(data["attacker"]))
        what = f"OK, le joueur {3 - int(data['attacker'])} ne peut pas perdre (nulle ou gain)"
    else:
        ok, nodes, max_ply = verify(moves, root, int(data["attacker"]))
        what = "OK, gain forcé prouvé"
    print(f"verify : {what if ok else 'ÉCHEC'} — {nodes} positions "
          f"vérifiées, {max_ply} demi-coups au plus après l'ouverture, {time.time() - t0:.1f} s")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
