"""
Certificats de preuve des premiers coups (branche feat/preuve-centre, lus avec
`git show`, sans changer de branche) :

- proof_*.json.gz : arbres de GAIN forcé de X. Chaque entrée de `moves` est une
  position où X (l'attaquant) est au trait, avec le coup qui gagne.
  Clé : "<49 chiffres du plateau>:<ligne><colonne> du dernier coup>:<joueur au trait>".

Deux usages :
  1. données d'entraînement : positions de milieu de partie à valeur PROUVÉE (gain pour
     le trait) avec le coup gagnant -> data/proofs.npz ;
  2. en jeu : ProofBook.move(board, player, last_move) rend le coup du certificat si la
     position (ou une de ses 8 symétries) y figure.
"""

from __future__ import annotations

import gzip
import json
import subprocess
from pathlib import Path

import numpy as np

from common import DATA_DIR, SCRIPT_DIR, SYM_PERM, encode_planes, legal_mask

REPO = SCRIPT_DIR.parent
BRANCH = "feat/preuve-centre"
WIN_FILES = ["proof_33", "proof_23", "proof_22", "proof_12", "proof_13"]


def git_read(path: str) -> bytes:
    return subprocess.run(["git", "show", f"{BRANCH}:{path}"], cwd=str(REPO),
                          capture_output=True, check=True).stdout


def load_cert(name: str) -> dict:
    return json.loads(gzip.decompress(git_read(f"script/solver/proofs/{name}.json.gz")))


def parse_key(key: str):
    b, last, side = key.split(":")
    board = np.array([int(ch) for ch in b], dtype=np.int8).reshape(7, 7)
    return board, int(side), (int(last[0]), int(last[1]))  # "rc" : ligne puis colonne


def export_training(out=DATA_DIR / "proofs.npz"):
    xs, mvs, bad = [], [], 0
    for name in WIN_FILES:
        cert = load_cert(name)
        for key, mv in cert["moves"].items():
            board, side, lm = parse_key(key)
            legal = legal_mask(board, side, lm)
            m = int(mv[0]) * 7 + int(mv[1])
            if board[lm] != 3 - side or not legal.reshape(-1)[m]:
                bad += 1
                continue
            xs.append(encode_planes(board, side, lm, legal))
            mvs.append(m)
        print(f"{name} : {len(cert['moves'])} positions", flush=True)
    np.savez_compressed(out, x=np.stack(xs).astype(np.uint8), move=np.array(mvs, dtype=np.int8),
                        value=np.zeros(len(mvs), dtype=np.int8))
    print(f"{len(mvs)} positions prouvées -> {out} (écartées : {bad})")


class ProofBook:
    """Coups gagnants des certificats, consultables sous les 8 symétries."""

    def __init__(self, cache=DATA_DIR / "proofbook.npz"):
        self.table: dict[bytes, int] = {}
        if Path(cache).exists():
            d = np.load(cache)
            for k, m in zip(d["keys"], d["moves"]):
                self.table[bytes(k)] = int(m)
        else:
            keys, moves = [], []
            for name in WIN_FILES:
                for key, mv in load_cert(name)["moves"].items():
                    board, side, lm = parse_key(key)
                    k = self._key(board.reshape(-1), side, lm[0] * 7 + lm[1])
                    self.table[k] = int(mv[0]) * 7 + int(mv[1])
                    keys.append(np.frombuffer(k, dtype=np.uint8))
                    moves.append(self.table[k])
            np.savez_compressed(cache, keys=np.stack(keys), moves=np.array(moves, dtype=np.int8))

    @staticmethod
    def _key(flat, side, li) -> bytes:
        return bytes(flat.astype(np.uint8).tolist()) + bytes([side, li])

    def move(self, board, player, last_move):
        """Coup prouvé gagnant (index 0..48) ou None."""
        if last_move is None:
            return None
        flat = board.reshape(-1)
        li = last_move[0] * 7 + last_move[1]
        for s in range(8):
            fs = np.empty(49, dtype=flat.dtype)
            fs[SYM_PERM[s]] = flat
            m = self.table.get(self._key(fs, player, int(SYM_PERM[s, li])))
            if m is not None:
                inv = int(np.flatnonzero(SYM_PERM[s] == m)[0])  # retour dans l'orientation réelle
                return inv
        return None


NONLOSS_FILES = [f"nonperte_{o}_{s}" for o in ("00", "01", "02", "03", "11") for s in ("X", "O")]


class NonLossBook(ProofBook):
    """Coups de NON-PERTE (nulle au moins) des ouvertures nulles, pour X comme pour O."""

    FILES = NONLOSS_FILES

    def __init__(self, cache=DATA_DIR / "nonlossbook.npz"):
        self.table = {}
        if Path(cache).exists():
            d = np.load(cache)
            for k, m in zip(d["keys"], d["moves"]):
                self.table[bytes(k)] = int(m)
            return
        bad = 0
        for name in self.FILES:
            for key, mv in load_cert(name)["moves"].items():
                board, side, lm = parse_key(key)
                m = int(mv[0]) * 7 + int(mv[1])
                if board[lm] == 3 - side and legal_mask(board, side, lm).reshape(-1)[m]:
                    self.table[self._key(board.reshape(-1), side, lm[0] * 7 + lm[1])] = m
                else:
                    bad += 1
            print(f"{name} : {len(self.table)} positions cumulées", flush=True)
        keys = np.stack([np.frombuffer(k, dtype=np.uint8) for k in self.table])
        np.savez_compressed(cache, keys=keys, moves=np.array(list(self.table.values()), dtype=np.int8))
        print(f"écartées : {bad}")


if __name__ == "__main__":
    export_training()
    pb = ProofBook()
    print(f"livre de preuves : {len(pb.table)} positions")
