"""Bot « cerveau » : le réseau valeur + politique entraîné en local (script/brain), joué sur CPU.

Ordre de décision (identique au bot du serveur local de script/brain) :
  1. coup d'un certificat de GAIN prouvé (livre de preuves) ;
  2. fin de partie résolue exactement (<= 16 cases vides, dans le budget de temps) ;
  3. coup de NON-PERTE prouvée (ouvertures nulles) ;
  4. recherche MCTS guidée par le réseau, arrêtée au temps (1 s visée, 2 s au maximum).

Fichiers (models/cerveau/, préparés par script/brain/export_site.py) : cerveau.onnx et
les livres en tableaux triés, ouverts en mémoire partagée (mmap) : les workers de l'API
ne chargent pas chacun ~1 Go de dictionnaires.

Configuration : BRAIN_DIR (dossier des fichiers), BRAIN_THREADS (fils ONNX, défaut 2),
BRAIN_TIME_S / BRAIN_TIME_MAX_S (1.0 / 2.0), BRAIN_TABLEBASE (base lue en lecture seule
pour les fins de partie, défaut : celle du moteur).
"""

from __future__ import annotations

import logging
import os
import sys
import threading
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BRAIN_SRC = REPO_ROOT / "script" / "brain"
for p in (REPO_ROOT / "script", BRAIN_SRC):
    if str(p) not in sys.path:
        sys.path.append(str(p))


def brain_dir() -> Path:
    return Path(os.environ.get("BRAIN_DIR") or REPO_ROOT / "models" / "cerveau")


def is_available() -> bool:
    d = brain_dir()
    if not (d / "cerveau.onnx").exists():
        return False
    try:
        import onnxruntime  # noqa: F401
    except ImportError:
        return False
    return True


def _pack_key(key: bytes) -> bytes:
    """Clé de livre de 51 octets -> 14 octets (voir script/brain/export_site.pack_keys)."""
    k = bytes(key[:49]) + b"\0\0\0"  # 49 cases complétées à 52
    cells = bytes(
        (k[i] << 6) | (k[i + 1] << 4) | (k[i + 2] << 2) | k[i + 3] for i in range(0, 52, 4)
    )
    return cells + bytes([((key[49] - 1) << 6) | key[50]])


class _SortedTable:
    """Clés triées (n, 14 empaquetées ou 51 brutes) en mmap ; .get(clé) -> coup ou None."""

    def __init__(self, keys_path: Path, moves_path: Path):
        self.keys = np.load(keys_path, mmap_mode="r")
        self.view = self.keys.view(f"V{self.keys.shape[1]}").ravel()
        self.moves = np.load(moves_path, mmap_mode="r")

    def get(self, key: bytes) -> Optional[int]:
        if self.keys.shape[1] == 14:
            key = _pack_key(key)
        k = np.frombuffer(key, dtype=f"V{len(key)}")[0]
        i = int(np.searchsorted(self.view, k))
        if i < len(self.view) and self.view[i] == k:
            return int(self.moves[i])
        return None


def _book(name: str):
    from proofs import ProofBook

    book = ProofBook.__new__(ProofBook)  # même .move() (8 symétries), autre stockage
    d = brain_dir()
    book.table = _SortedTable(d / f"{name}_cles.npy", d / f"{name}_coups.npy")
    return book


def _default_tablebase() -> Optional[Path]:
    env = (os.environ.get("BRAIN_TABLEBASE") or os.environ.get("ENGINE_TABLEBASE")
           or os.environ.get("TABLEBASE_DB_PATH"))
    p = Path(env) if env else REPO_ROOT / "script" / "solver" / "data" / "tablebase.db"
    return p if p.exists() else None


_evaluator = None
_evaluator_lock = threading.Lock()


def shared_evaluator():
    """Une seule session ONNX par processus, partagée par tous les niveaux et l'analyse.

    (onnxruntime accepte des appels concurrents sur une même session.) BRAIN_THREADS fils de
    calcul par appel : 1 sur le serveur, pour qu'une partie occupe un cœur au plus.
    """
    global _evaluator
    with _evaluator_lock:
        if _evaluator is None:
            from fast import OnnxEvaluator

            _evaluator = OnnxEvaluator(brain_dir() / "cerveau.onnx",
                                       int(os.environ.get("BRAIN_THREADS", "2")))
    return _evaluator


class BrainBot:
    """Joueur « cerveau » pour un GameEngine du site. Un appel à la fois (verrou)."""

    def __init__(self, time_s: Optional[float] = None, time_max_s: Optional[float] = None,
                 sims: Optional[int] = None, use_books: bool = True, temperature: float = 0.0,
                 random_rate: float = 0.0, solve_max: int = 16, use_tablebase: bool = True,
                 top_k: int = 0, miss_win: float = 0.0, miss_block: float = 0.0):
        """Réglages de force (niveaux bridés) :

        sims=0 : pas de recherche, coup tiré dans la politique du réseau (`temperature`,
        0 = le coup préféré) ; sims>0 : recherche à nombre fixe de simulations ; sinon au temps.
        random_rate : part de coups joués au hasard. use_books / use_tablebase / solve_max :
        preuves, base de fins de partie et résolution exacte des fins (0 = désactivée).

        Jeu « humain » (niveaux faibles, sims=0) : plutôt que des coups au hasard, des erreurs
        plausibles. top_k : on ne choisit que parmi les k coups que l'intuition préfère ;
        miss_win / miss_block : probabilité de ne pas voir sa victoire immédiate / la victoire
        immédiate adverse à bloquer (sinon on la joue toujours, comme un joueur attentif).
        """
        from endgame import EndgameSolver
        from mcts import TablebaseOracle
        from player import BrainPlayer

        self.temperature = temperature
        self.random_rate = random_rate
        self.top_k = int(top_k)
        self.miss_win = float(miss_win)
        self.miss_block = float(miss_block)
        self.policy_only = sims == 0
        threads = int(os.environ.get("BRAIN_THREADS", "2"))
        t = float(time_s if time_s is not None else os.environ.get("BRAIN_TIME_S", "1.0"))
        tmax = float(time_max_s if time_max_s is not None else os.environ.get("BRAIN_TIME_MAX_S", "2.0"))
        if sims is not None:  # nombre fixe de simulations (niveaux bridés) : pas de budget de temps
            t = tmax = 0.0
        tb = _default_tablebase() if use_tablebase else None
        self.oracle = TablebaseOracle(str(tb) if tb else None, cache_size=100_000)
        self.player = BrainPlayer(
            shared_evaluator(), self.oracle, sims=sims or 400,
            solve_max=solve_max, proofbook=_book("preuves") if use_books else None,
            nonloss=_book("non_perte") if use_books else None, time_target=t, time_max=tmax)
        self.player.solver = EndgameSolver(cache_size=300_000, max_nodes=3_000_000)
        self.player.temperature = 0.0 if self.policy_only else temperature  # tirage sur les visites
        self.rng = np.random.default_rng()
        self._lock = threading.Lock()
        logger.info("Cerveau chargé (%s, %d fils, %.1f s / %.1f s, tablebase %s)",
                    brain_dir() / "cerveau.onnx", threads, t, tmax, tb)

    @staticmethod
    def _position(engine) -> Tuple[np.ndarray, int, Optional[Tuple[int, int]]]:
        state = engine.get_state()
        board = np.asarray(state.board, dtype=np.int8).copy()
        last = None
        if state.action_history:
            _, r, c = state.action_history[-1]
            last = (int(r), int(c))
        return board, int(state.current_player), last

    def choose_move(self, engine) -> Optional[Tuple[int, int]]:
        valid = engine.get_valid_actions()
        if not valid:
            return None
        if self.random_rate > 0 and self.rng.random() < self.random_rate:
            return tuple(valid[int(self.rng.integers(len(valid)))])
        board, player, last = self._position(engine)
        if self.policy_only and (self.top_k or self.miss_win or self.miss_block):
            tactic = self._tactic(board, player, valid)
            if tactic is not None:
                return tactic
        with self._lock:
            if self.policy_only:
                mv = self._policy_move(board, player, last)
            else:
                mv = int(self.player.move(board, player, last, self.rng))
        move = divmod(mv, 7)
        if move not in valid:  # ne devrait jamais arriver : sécurité
            logger.warning("Cerveau : coup illégal %s, repli", move)
            return valid[0]
        return move

    def _policy_move(self, board, player, last) -> int:
        """Coup tiré dans la politique du réseau (sans recherche), après preuve / fin exacte."""
        p = self.player
        if p.proofbook is not None:
            m = p.proofbook.move(board, player, last)
            if m is not None:
                return int(m)
        if int((board == 0).sum()) <= p.solve_max:
            p.solver.nodes = 0
            p.solver.deadline = 0.0
            try:
                _, m = p.solver.solve_board(board, player, last)
                if m >= 0:
                    return int(m)
            except Exception:
                pass
        from common import encode_planes, legal_mask

        legal = legal_mask(board, player, last).reshape(-1)
        _, logits, _ = p.ev(encode_planes(board, player, last)[None])
        lg = np.where(legal, logits[0].reshape(-1), -np.inf)
        if self.top_k and self.top_k < int(legal.sum()):
            cut = np.sort(lg[np.isfinite(lg)])[-self.top_k]
            lg = np.where(lg >= cut, lg, -np.inf)
        if self.temperature <= 1e-6:
            return int(np.argmax(lg))
        z = (lg - lg.max()) / self.temperature
        pr = np.exp(z)
        pr /= pr.sum()
        return int(self.rng.choice(49, p=pr))

    def _tactic(self, board, player, valid) -> Optional[Tuple[int, int]]:
        """Victoire immédiate, sinon blocage de la victoire adverse — sauf « distraction »."""
        from api.services.move_explain import _wins

        opp = 2 if player == 1 else 1
        wins = [m for m in valid if _wins(board, m[0], m[1], player)]
        if wins and self.rng.random() >= self.miss_win:
            return tuple(wins[int(self.rng.integers(len(wins)))])
        blocks = [m for m in valid if _wins(board, m[0], m[1], opp)]
        if blocks and not wins and self.rng.random() >= self.miss_block:
            return tuple(blocks[int(self.rng.integers(len(blocks)))])
        return None

    def last_info(self) -> Dict[str, Any]:
        return dict(self.player.last)


# ---------------------------------------------------------------- analyse (barre V/N/D, coups)
_analyzer = None
_analyzer_lock = threading.Lock()


def _get_analyzer():
    global _analyzer
    with _analyzer_lock:
        if _analyzer is None:
            _analyzer = (shared_evaluator(), threading.Lock())
    return _analyzer


def wdl_for_p1(wdl_to_move, player: int) -> Dict[str, float]:
    """(gain, nul, perte) du joueur au trait -> chances de X (joueur 1), nul, O."""
    w, d, l = (float(v) for v in wdl_to_move)
    return {"p1": w, "draw": d, "p2": l} if player == 1 else {"p1": l, "draw": d, "p2": w}


def wdl_p1_of(analysis: Dict[str, Any], cp: int) -> Dict[str, float]:
    """Chances (X gagne, nul, O gagne) d'une analyse, quelle que soit sa source.

    Cerveau : ses chances. Position prouvée : 100 % sur l'issue. Estimation à un seul taux
    (moteur, MCTS) : sans part de nul.
    """
    if analysis.get("wdl_p1"):
        return analysis["wdl_p1"]
    moves = analysis.get("moves") or []
    best = max((float(m["win_rate"]) for m in moves), default=0.5)
    exact = bool(analysis.get("exact"))
    if exact and best >= 0.995:
        to_move = (1.0, 0.0, 0.0)
    elif exact and best <= 0.005:
        to_move = (0.0, 0.0, 1.0)
    elif analysis.get("position_status") == "proven_draw" or (exact and abs(best - 0.5) < 0.01):
        to_move = (0.0, 1.0, 0.0)
    else:
        pwr = float(analysis.get("position_win_rate", best))
        to_move = (pwr, 0.0, 1.0 - pwr)
    return wdl_for_p1(to_move, cp)


def best_analysis(tb_analysis, board, player: int, last_move) -> Optional[Dict[str, Any]]:
    """Choix de la source d'analyse : preuve (tablebase, livre) > cerveau > estimation de la base.

    Renvoie None si ni la base ni le cerveau n'ont d'avis (l'appelant garde son repli MCTS).
    """
    if tb_analysis is not None and tb_analysis.get("exact"):
        return tb_analysis
    if is_available():
        try:
            return analyze_position(board, player, last_move)
        except Exception:  # le cerveau ne doit jamais casser l'analyse
            logger.exception("analyse cerveau")
    return tb_analysis


_oracle = None


def _search_refine(board, player, last_move, moves, ev, lock) -> None:
    """Petite recherche (BRAIN_ANALYSIS_SIMS, défaut 64) pour stabiliser les valeurs.

    L'avis à un demi-coup (max des suites vues par le réseau) est biaisé en faveur du joueur au
    trait : d'une position à la suivante la courbe faisait des dents de scie (écart moyen entre
    coups consécutifs ÷ 3 avec 64 simulations, mesuré sur une partie de 38 coups). Les coups
    visités prennent la valeur de la recherche ; le nul garde la part donnée par le réseau.
    """
    global _oracle
    sims = int(os.environ.get("BRAIN_ANALYSIS_SIMS", "64"))
    if sims <= 0:
        return
    from mcts import TablebaseOracle, make_root, run_search

    if _oracle is None:
        tb = _default_tablebase()
        _oracle = TablebaseOracle(str(tb) if tb else None, cache_size=100_000)
    root = make_root(np.asarray(board, dtype=np.int8), player, last_move, _oracle)
    with lock:
        run_search([root], sims, [ev], _oracle)
    if root.moves is None or root.Nv is None:
        return
    by_cell = {(int(m) // 7, int(m) % 7): i for i, m in enumerate(root.moves)}
    for mv in moves:
        i = by_cell.get((mv["row"], mv["col"]))
        if i is None or root.Nv[i] < 4:
            continue
        q = float(root.Wv[i] / root.Nv[i])  # -1..1, vu du joueur au trait
        d = float(mv["wdl"][1])
        w = max(0.0, min(1.0 - d, (1.0 - d + q) / 2))
        l = max(0.0, 1.0 - d - w)
        mv["wdl"] = [round(w, 4), round(d, 4), round(l, 4)]
        mv["win_rate"] = round(w + 0.5 * d, 4)
        mv["visits"] = int(root.Nv[i])


def analyze_position(board, player: int, last_move) -> Optional[Dict[str, Any]]:
    """Avis du cerveau : chances V/N/D de la position et de chaque coup.

    Un passage du réseau sur toutes les suites (<= 50 positions), puis une petite recherche
    (64 simulations, ~0,1 s) qui stabilise les valeurs des coups sérieux.
    Les valeurs sont celles du réseau, pas une preuve : `exact` reste faux.
    """
    from common import encode_planes, is_win, legal_mask

    board = np.asarray(board, dtype=np.int8)
    legal = legal_mask(board, player, last_move)
    cells = [(int(r), int(c)) for r, c in zip(*np.nonzero(legal))]
    if not cells:
        return None
    opp = 2 if player == 1 else 1
    xs = [encode_planes(board, player, last_move, legal)]
    child_wdl: Dict[Tuple[int, int], Tuple[float, float, float]] = {}
    pending = []
    for r, c in cells:
        b2 = board.copy()
        b2[r, c] = player
        if is_win(b2, r, c):
            child_wdl[(r, c)] = (1.0, 0.0, 0.0)
            continue
        lg2 = legal_mask(b2, opp, (r, c))
        if not lg2.any():  # adversaire bloqué ou plateau plein : nulle
            child_wdl[(r, c)] = (0.0, 1.0, 0.0)
            continue
        xs.append(encode_planes(b2, opp, (r, c), lg2))
        pending.append((r, c))
    ev, lock = _get_analyzer()
    with lock:
        _, logits, pv = ev(np.stack(xs))
    for i, rc in enumerate(pending, start=1):
        w, d, l = pv[i]
        child_wdl[rc] = (float(l), float(d), float(w))  # vu du joueur qui vient de jouer
    lg = logits[0].reshape(-1)[[r * 7 + c for r, c in cells]]
    prior = np.exp(lg - lg.max())
    prior /= prior.sum()
    moves = []
    for (r, c), p in zip(cells, prior):
        w, d, l = child_wdl[(r, c)]
        moves.append({"row": r, "col": c, "win_rate": round(w + 0.5 * d, 4),
                      "wdl": [round(w, 4), round(d, 4), round(l, 4)], "prior": round(float(p), 4)})
    _search_refine(board, player, last_move, moves, ev, lock)
    # Meilleur coup = le plus visité par la recherche ; valeur de la position = la sienne.
    moves.sort(key=lambda m: (-m.get("visits", 0), -m["win_rate"], -m["prior"]))
    best = moves[0]
    pos = best["wdl"]
    moves.sort(key=lambda m: (-m["win_rate"], -m["prior"]))
    return {
        "moves": moves,
        "best_move": [best["row"], best["col"]],
        "position_win_rate": best["win_rate"],
        "wdl": [round(float(v), 4) for v in pos],
        "wdl_p1": wdl_for_p1(pos, player),
        "source": "cerveau",
        "exact": False,
        "label": "Estimé (cerveau)",
    }
