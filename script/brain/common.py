"""
Outils partagés du cerveau 4mation : décodage des positions de la tablebase,
règles (coups légaux, alignement), encodage en plans pour le réseau, symétries.

Rien ici n'écrit dans une base : la tablebase s'ouvre en lecture seule (open_ro).
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import numpy as np

N = 7
SCRIPT_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.append(str(SCRIPT_DIR))  # en fin : les modules de brain/ restent prioritaires

DEFAULT_DB = SCRIPT_DIR / "solver" / "data" / "tablebase_regle_nulle.db"
DATA_DIR = Path(__file__).resolve().parent / "data"

# Classes de valeur, du point de vue du joueur au trait.
RESULT_TO_CLASS = {"W": 0, "D": 1, "L": 2}
CLASS_NAMES = ["gain", "nulle", "perte"]

NEIGH = [(dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if dr or dc]


def open_ro(db_path: str | Path = DEFAULT_DB) -> sqlite3.Connection:
    """Ouvre la base en LECTURE SEULE (URI mode=ro) : aucune écriture possible."""
    p = Path(db_path).resolve().as_posix()
    conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True, check_same_thread=False)
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute("PRAGMA query_only=1")
    return conn


def board_from_blob(blob: bytes) -> np.ndarray:
    """13 octets (2 bits/case) -> plateau 7x7 int8 (0 vide, 1, 2)."""
    a = np.frombuffer(bytes(blob).ljust(13, b"\0"), dtype=np.uint8)
    bits = np.stack([(a >> s) & 3 for s in (0, 2, 4, 6)], axis=1).reshape(-1)[: N * N]
    return bits.astype(np.int8).reshape(N, N)


def legal_mask(board: np.ndarray, player: int, last_move) -> np.ndarray:
    """Masque 7x7 des coups légaux (mêmes règles que game/game_state.py)."""
    empty = board == 0
    if last_move is None or last_move[0] is None or last_move[0] < 0:
        return empty.copy()
    lr, lc = last_move
    m = np.zeros((N, N), dtype=bool)
    for dr, dc in NEIGH:
        r, c = lr + dr, lc + dc
        if 0 <= r < N and 0 <= c < N and empty[r, c]:
            m[r, c] = True
    if m.any():
        return m
    opp = 2 if player == 1 else 1
    o = np.pad(board == opp, 1)
    near = np.zeros((N, N), dtype=bool)
    for dr, dc in NEIGH:
        near |= o[1 + dr : 1 + dr + N, 1 + dc : 1 + dc + N]
    return empty & near


def is_win(board: np.ndarray, r: int, c: int) -> bool:
    p = board[r, c]
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        n = 1
        for s in (1, -1):
            rr, cc = r + dr * s, c + dc * s
            while 0 <= rr < N and 0 <= cc < N and board[rr, cc] == p:
                n += 1
                rr += dr * s
                cc += dc * s
        if n >= 4:
            return True
    return False


def encode_planes(board: np.ndarray, player: int, last_move, legal: np.ndarray | None = None) -> np.ndarray:
    """4 plans 7x7 (uint8) : pierres du trait, pierres adverses, coups légaux, dernier coup."""
    if legal is None:
        legal = legal_mask(board, player, last_move)
    opp = 2 if player == 1 else 1
    x = np.zeros((4, N, N), dtype=np.uint8)
    x[0] = board == player
    x[1] = board == opp
    x[2] = legal
    if last_move is not None and last_move[0] is not None and last_move[0] >= 0:
        x[3, last_move[0], last_move[1]] = 1
    return x


# --- Symétries (même convention que solver/symmetry.py) --------------------
def _sym_index_maps() -> np.ndarray:
    """perm[s, i] = index destination de la case i sous la symétrie s (0..7)."""
    from solver.symmetry import ALL_SYMMETRIES, transform_cell

    perm = np.zeros((8, N * N), dtype=np.int64)
    for s in ALL_SYMMETRIES:
        for r in range(N):
            for c in range(N):
                nr, nc = transform_cell(r, c, s)
                perm[int(s), r * N + c] = nr * N + nc
    return perm


SYM_PERM = _sym_index_maps()
