"""
Solveur exact de fin de partie (pur Python, bitboards, un seul cœur).

Pour une position avec peu de cases vides, rend la valeur exacte pour le joueur au
trait (+1 gain, 0 nulle, -1 perte) et un meilleur coup. Règles du 4mation :
  - coup sur une case vide adjacente au dernier coup ; si aucune, case vide
    adjacente à une pierre adverse ;
  - 4 alignés = gain ; plateau plein = nulle ;
  - joueur sans coup légal sur plateau non plein = NULLE (règle du joueur bloqué).

Le résultat est mémorisé (cache partagé entre les appels).

  from endgame import EndgameSolver
  s = EndgameSolver(max_empty=10)
  v, mv = s.solve_planes(x)      # x : plans (4,7,7) du cerveau
"""

from __future__ import annotations

import sys
import time
from collections import OrderedDict

import numpy as np

N = 7
CELLS = 49
FULL = (1 << CELLS) - 1

# Voisins (8 directions) de chaque case
NEIGH = [0] * CELLS
for r in range(N):
    for c in range(N):
        m = 0
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr or dc:
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < N and 0 <= cc < N:
                        m |= 1 << (rr * N + cc)
        NEIGH[r * N + c] = m

# Lignes de 4 passant par chaque case
LINES = [[] for _ in range(CELLS)]
for r in range(N):
    for c in range(N):
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            cells = [(r + k * dr, c + k * dc) for k in range(4)]
            if all(0 <= a < N and 0 <= b < N for a, b in cells):
                m = 0
                for a, b in cells:
                    m |= 1 << (a * N + b)
                for a, b in cells:
                    LINES[a * N + b].append(m)


def makes_four(stones: int, cell: int) -> bool:
    """`stones` contient déjà la pierre posée en `cell`."""
    for m in LINES[cell]:
        if stones & m == m:
            return True
    return False


def bits(x: int):
    while x:
        low = x & -x
        yield low.bit_length() - 1
        x ^= low


def legal(my: int, opp: int, last: int) -> int:
    empty = FULL & ~(my | opp)
    if last < 0:
        return empty
    m = NEIGH[last] & empty
    if m:
        return m
    near = 0
    for b in bits(opp):
        near |= NEIGH[b]
    return near & empty


class Budget(Exception):
    """Plafond de nœuds atteint : position abandonnée (valeur inconnue)."""


class EndgameSolver:
    def __init__(self, max_empty: int = 10, cache_size: int = 4_000_000, max_nodes: int = 0):
        self.max_empty = max_empty
        self.max_nodes = max_nodes  # 0 = sans plafond
        self.deadline = 0.0  # 0 = sans limite de temps (sinon time.perf_counter() à ne pas dépasser)
        self.cache: dict[tuple, int] = {}
        self.cache_size = cache_size
        self.nodes = 0
        sys.setrecursionlimit(10000)

    # valeur pour le joueur au trait (`my`), le dernier coup ayant été joué par `opp`
    def _solve(self, my: int, opp: int, last: int) -> int:
        key = (my, opp, last)
        v = self.cache.get(key)
        if v is not None:
            return v
        self.nodes += 1
        if self.max_nodes and self.nodes > self.max_nodes:
            raise Budget()
        if self.deadline and not self.nodes & 2047 and time.perf_counter() > self.deadline:
            raise Budget()
        moves = legal(my, opp, last)
        if not moves:
            v = 0  # joueur bloqué : nulle
        else:
            occ = my | opp
            # gain immédiat ?
            win = False
            for mv in bits(moves):
                if makes_four(my | (1 << mv), mv):
                    win = True
                    break
            if win:
                v = 1
            else:
                # coups qui bloquent un gain immédiat adverse d'abord
                order_first, order_rest = [], []
                for mv in bits(moves):
                    if makes_four(opp | (1 << mv), mv):
                        order_first.append(mv)
                    else:
                        order_rest.append(mv)
                best = -2
                full_after = (occ | 0).bit_count() + 1 == CELLS
                for mv in order_first + order_rest:
                    if full_after:
                        val = 0
                    else:
                        val = -self._solve(opp, my | (1 << mv), mv)
                    if val > best:
                        best = val
                        if best == 1:
                            break
                v = best
        if len(self.cache) >= self.cache_size:
            self.cache.clear()
        self.cache[key] = v
        return v

    def solve(self, my: int, opp: int, last: int):
        """(valeur, meilleur coup) pour le joueur au trait. Coup = index 0..48 ou -1."""
        moves = legal(my, opp, last)
        if not moves:
            return 0, -1
        occ = my | opp
        best, best_mv = -2, -1
        # coups gagnants immédiats d'abord
        ordered = sorted(bits(moves), key=lambda m: (not makes_four(my | (1 << m), m),
                                                     not makes_four(opp | (1 << m), m)))
        for mv in ordered:
            if makes_four(my | (1 << mv), mv):
                return 1, mv
            if occ.bit_count() + 1 == CELLS:
                val = 0
            else:
                val = -self._solve(opp, my | (1 << mv), mv)
            if val > best:
                best, best_mv = val, mv
                if best == 1:
                    break
        return best, best_mv

    def solve_board(self, board: np.ndarray, player: int, last_move):
        flat = board.reshape(-1)
        my = opp = 0
        for i in np.flatnonzero(flat == player):
            my |= 1 << int(i)
        for i in np.flatnonzero(flat == 3 - player):
            opp |= 1 << int(i)
        last = -1 if last_move is None else last_move[0] * N + last_move[1]
        return self.solve(my, opp, last)

    def solve_planes(self, x: np.ndarray):
        my = opp = 0
        for i in np.flatnonzero(x[0].reshape(-1)):
            my |= 1 << int(i)
        for i in np.flatnonzero(x[1].reshape(-1)):
            opp |= 1 << int(i)
        lm = np.flatnonzero(x[3].reshape(-1))
        last = int(lm[0]) if len(lm) else -1
        return self.solve(my, opp, last)
