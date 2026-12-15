"""
Recherche MCTS guidée par le réseau (style AlphaZero), sur beaucoup de parties à la fois.

Toutes les parties avancent au même rythme : à chaque simulation, chaque partie
descend jusqu'à une feuille ; les feuilles à évaluer sont envoyées au réseau en un
seul lot sur la carte graphique.

Oracle exact : une feuille avec peu de cases vides (<= tb_max_empty) est cherchée dans
la tablebase (LECTURE SEULE) ; si elle y est, sa valeur exacte remplace le réseau.

Convention de valeur : nombre dans [-1, 1] du point de vue du joueur au trait du nœud
(gain +1, nulle 0, perte -1).
"""

from __future__ import annotations

import math
from collections import OrderedDict

import numpy as np

from common import N, SYM_PERM, encode_planes, is_win, legal_mask, open_ro

# ---------------------------------------------------------------- hash canonique rapide
from solver.position_hasher import HASHER

_K = np.zeros((49, 3), dtype=np.uint64)
for (r, c, p), v in HASHER._zobrist_keys.items():
    _K[r * 7 + c, p] = np.uint64(v)
_PK = {p: np.uint64(v) for p, v in HASHER._zobrist_player_keys.items()}
_INV = np.empty_like(SYM_PERM)
for _s in range(8):
    _INV[_s, SYM_PERM[_s]] = np.arange(49)
_AR = np.arange(49)


def canonical_hash(board: np.ndarray, player: int, last_move) -> str:
    """Même résultat que HASHER.hash_key (forme canonique, Zobrist minimal), vectorisé."""
    flat = board.reshape(-1)
    bs = flat[_INV]  # (8,49) : plateau sous chaque symétrie
    keys = np.bitwise_xor.reduce(_K[_AR[None, :], bs], axis=1) ^ _PK[player]
    if last_move is not None:
        li = last_move[0] * 7 + last_move[1]
        keys = keys ^ (SYM_PERM[:, li].astype(np.uint64) << np.uint64(32))
    return f"{int(keys.min()):016x}"


class TablebaseOracle:
    """Valeur exacte depuis la tablebase (lecture seule), avec cache."""

    VAL = {"W": 1.0, "D": 0.0, "L": -1.0}

    def __init__(self, db_path, max_empty: int = 12, cache_size: int = 500_000,
                 solver_leaf_max: int = 0, solver_root_max: int = 0):
        """solver_leaf_max / solver_root_max : au-delà de la base, résoudre exactement
        (endgame.py) les feuilles / la racine ayant au plus ce nombre de cases vides.
        0 = solveur désactivé (base seule)."""
        self.conn = open_ro(db_path) if db_path else None
        self.max_empty = max_empty
        self.solver_leaf_max = solver_leaf_max
        self.solver_root_max = solver_root_max
        self.solver = None
        if solver_leaf_max or solver_root_max:
            from endgame import EndgameSolver

            self.solver = EndgameSolver(cache_size=800_000)  # RAM : ~2 Go -> < 1 Go par processus
        self.solved = 0
        self.cache: OrderedDict[str, float | None] = OrderedDict()
        self.cache_size = cache_size
        self.hits = self.misses = 0

    def value(self, board, player, last_move, empty, root=False):
        v = self._db_value(board, player, last_move, empty)
        if v is None and self.solver is not None:
            lim = self.solver_root_max if root else self.solver_leaf_max
            if empty <= lim:
                v = float(self.solver.solve_board(board, player, last_move)[0])
                self.solved += 1
        return v

    def _db_value(self, board, player, last_move, empty):
        if self.conn is None or empty > self.max_empty:
            return None
        h = canonical_hash(board, player, last_move)
        if h in self.cache:
            v = self.cache[h]
        else:
            row = self.conn.execute("SELECT result FROM positions WHERE hash=?", (h,)).fetchone()
            v = self.VAL.get(row[0]) if row else None
            self.cache[h] = v
            if len(self.cache) > self.cache_size:
                for _ in range(self.cache_size // 10):
                    self.cache.popitem(last=False)
        if v is None:
            self.misses += 1
        else:
            self.hits += 1
        return v


# ---------------------------------------------------------------- réseau en lots
class Evaluator:
    def __init__(self, net, device):
        self.net = net
        self.device = device

    def __call__(self, x: np.ndarray):
        import torch  # import tardif : le site (ONNX) n'a pas torch

        with torch.no_grad():
            return self._call(torch, x)

    def _call(self, torch, x):
        t = torch.from_numpy(x).to(self.device).float()
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=self.device == "cuda"):
            v, p = self.net(t)
        pv = torch.softmax(v.float(), 1)
        val = (pv[:, 0] - pv[:, 2]).cpu().numpy()
        return val, p.float().cpu().numpy(), pv.cpu().numpy()


# ---------------------------------------------------------------- arbre
class Node:
    __slots__ = ("board", "player", "lm", "empty", "moves", "P", "Nv", "Wv", "children",
                 "terminal", "value", "x")

    def __init__(self, board, player, lm, empty):
        self.board = board
        self.player = player
        self.lm = lm
        self.empty = empty
        self.moves = None  # indices des coups légaux (np.int64)
        self.P = self.Nv = self.Wv = None
        self.children = None
        self.terminal = False
        self.value = 0.0
        self.x = None

    @property
    def expanded(self):
        return self.P is not None


def make_child(parent: Node, move: int, oracle: TablebaseOracle | None) -> Node:
    """Crée la position après `move`. Marque terminal / exact si possible ; sinon à évaluer."""
    r, c = divmod(int(move), 7)
    b = parent.board.copy()
    b[r, c] = parent.player
    nxt = 3 - parent.player
    node = Node(b, nxt, (r, c), parent.empty - 1)
    if is_win(b, r, c):
        node.terminal, node.value = True, -1.0  # le joueur au trait vient de perdre
        return node
    if node.empty == 0:
        node.terminal, node.value = True, 0.0
        return node
    legal = legal_mask(b, nxt, (r, c))
    if not legal.any():
        node.terminal, node.value = True, 0.0  # règle : pas de coup légal = nulle
        return node
    node.moves = np.flatnonzero(legal)
    if oracle is not None:
        v = oracle.value(b, nxt, (r, c), node.empty)
        if v is not None:
            node.terminal, node.value = True, v
            return node
    node.x = encode_planes(b, nxt, (r, c), legal)
    return node


def make_root(board, player, lm, oracle=None, use_oracle=False) -> Node:
    empty = int((board == 0).sum())
    node = Node(board.copy(), player, lm, empty)
    legal = legal_mask(board, player, lm)
    node.moves = np.flatnonzero(legal)
    if len(node.moves) == 0:
        node.terminal, node.value = True, 0.0
        return node
    if use_oracle and oracle is not None:
        v = oracle.value(board, player, lm, empty, root=True)
        if v is not None:
            node.terminal, node.value = True, v
            return node
    node.x = encode_planes(board, player, lm, legal)
    return node


def expand(node: Node, logits: np.ndarray, value: float):
    lg = logits[node.moves]
    lg = lg - lg.max()
    p = np.exp(lg)
    node.P = p / p.sum()
    k = len(node.moves)
    node.Nv = np.zeros(k, dtype=np.float64)
    node.Wv = np.zeros(k, dtype=np.float64)
    node.children = [None] * k
    node.value = float(value)
    node.x = None


def add_noise(node: Node, rng, alpha=0.5, eps=0.25):
    if node.P is None or len(node.P) < 2:
        return
    node.P = (1 - eps) * node.P + eps * rng.dirichlet([alpha] * len(node.P))


C_PUCT = 1.5
FPU = 0.2  # un coup jamais visité vaut « valeur du parent − FPU »


def select_leaf(root: Node, oracle):
    """Descend jusqu'à une feuille. Retourne (chemin [(nœud, i)], feuille)."""
    node = root
    path = []
    while True:
        if node.terminal or not node.expanded:
            return path, node
        n_tot = node.Nv.sum()
        q = np.where(node.Nv > 0, node.Wv / np.maximum(node.Nv, 1), node.value - FPU)
        u = C_PUCT * node.P * math.sqrt(n_tot + 1) / (1 + node.Nv)
        i = int(np.argmax(q + u))
        path.append((node, i))
        child = node.children[i]
        if child is None:
            child = make_child(node, node.moves[i], oracle)
            node.children[i] = child
            return path, child
        node = child


def backup(path, leaf_value: float):
    v = leaf_value
    for node, i in reversed(path):
        v = -v
        node.Nv[i] += 1
        node.Wv[i] += v


def evaluate_nodes(nodes, evaluator):
    if not nodes:
        return
    x = np.stack([n.x for n in nodes])
    vals, logits, _ = evaluator(x)
    for n, v, lg in zip(nodes, vals, logits):
        expand(n, lg, v)


def run_search(roots, sims, evaluators, oracle, rng=None, noise=False):
    """Lance `sims` simulations sur chaque racine. evaluators[i] = évaluateur de la racine i.

    Les racines non encore évaluées le sont d'abord. Les feuilles sont regroupées par
    évaluateur (un même réseau = un seul lot).
    """
    groups = {}
    for r, ev in zip(roots, evaluators):
        if not r.terminal and not r.expanded:
            groups.setdefault(id(ev), (ev, []))[1].append(r)
    for ev, nodes in groups.values():
        evaluate_nodes(nodes, ev)
    if noise and rng is not None:
        for r in roots:
            if not r.terminal:
                add_noise(r, rng)
    for _ in range(sims):
        pending = {}
        for r, ev in zip(roots, evaluators):
            if r.terminal:
                continue
            path, leaf = select_leaf(r, oracle)
            if leaf.terminal:
                backup(path, leaf.value)
            elif leaf.expanded:  # déjà évaluée (atteinte deux fois) : réutilise sa valeur
                backup(path, leaf.value)
            else:
                pending.setdefault(id(ev), (ev, []))[1].append((path, leaf))
        for ev, items in pending.values():
            # une même feuille peut apparaître une seule fois par lot (un chemin par racine)
            evaluate_nodes([leaf for _, leaf in items], ev)
            for path, leaf in items:
                backup(path, leaf.value)


def visit_policy(root: Node) -> np.ndarray:
    pi = np.zeros(49, dtype=np.float32)
    if root.Nv is not None and root.Nv.sum() > 0:
        pi[root.moves] = root.Nv / root.Nv.sum()
    return pi


def choose(root: Node, temperature: float, rng) -> int:
    n = root.Nv
    if temperature <= 1e-6:
        best = np.flatnonzero(n == n.max())
        return int(root.moves[rng.choice(best)])
    p = n ** (1.0 / temperature)
    p = p / p.sum()
    return int(root.moves[rng.choice(len(p), p=p)])


def advance(root: Node, move: int, oracle) -> Node:
    """Nouvelle racine après `move` (réutilise le sous-arbre)."""
    i = int(np.flatnonzero(root.moves == move)[0]) if root.moves is not None else -1
    child = root.children[i] if (root.children is not None and i >= 0) else None
    if child is None:
        child = make_child(root, move, oracle)
    # la position réellement jouée peut être résolue plus loin que les feuilles
    if (not child.terminal and oracle is not None and oracle.solver is not None
            and child.empty <= oracle.solver_root_max):
        v = oracle.value(child.board, child.player, child.lm, child.empty, root=True)
        if v is not None:
            child.terminal, child.value = True, v
    return child
