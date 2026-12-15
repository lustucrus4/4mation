"""Puzzles « trouve le bon coup » tirés des erreurs du joueur dans ses propres parties.

Pour chaque coup du joueur, on analyse la position d'avant (tablebase/livres exacts, sinon le
cerveau) : si un coup était nettement meilleur que celui joué, la position devient un puzzle.
La solution n'est pas envoyée au navigateur : chaque essai est vérifié ici, sur la même analyse.
"""

from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Sequence, Tuple

from api.services.brain_bot import best_analysis
from api.services.move_explain import explain_best, explain_played
from api.services.tablebase_lookup import get_tablebase_lookup
from game.game_engine import GameEngine

# Écart minimal (en score attendu) entre le meilleur coup et le coup joué pour en faire un puzzle,
# et score minimal du meilleur coup (on ne fait pas un puzzle d'une position déjà perdue).
MIN_GAP = 0.2
MIN_BEST = 0.45
# Un essai est accepté s'il est presque aussi bon que le meilleur coup.
TOLERANCE = 0.05
MAX_MOVES = 49

_cache: "OrderedDict[Tuple, Dict[str, Any]]" = OrderedDict()
_cache_lock = threading.Lock()
_CACHE_SIZE = 4000


def _replay(history: Sequence[Dict[str, Any]]) -> GameEngine:
    eng = GameEngine()
    eng.reset()
    for h in history:
        eng.step((int(h["row"]), int(h["col"])))
    return eng


def _last(eng: GameEngine) -> Optional[Tuple[int, int]]:
    hist = eng.get_state().action_history
    if not hist:
        return None
    _, r, c = hist[-1]
    return (int(r), int(c))


def _analyze(eng: GameEngine) -> Optional[Dict[str, Any]]:
    """Analyse de la position (mise en cache : même position = même réponse)."""
    st = eng.get_state()
    last = _last(eng)
    key = (st.board.tobytes(), int(st.current_player), last)
    with _cache_lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    tb = None
    try:
        tb = get_tablebase_lookup().analyze_position(st.board, int(st.current_player), last)
    except Exception:
        tb = None
    a = best_analysis(tb, st.board, int(st.current_player), last)
    if not a or not a.get("moves"):
        return None
    with _cache_lock:
        _cache[key] = a
        while len(_cache) > _CACHE_SIZE:
            _cache.popitem(last=False)
    return a


def _rate(a: Dict[str, Any], rc: Sequence[int]) -> Optional[float]:
    for m in a.get("moves") or []:
        if int(m["row"]) == int(rc[0]) and int(m["col"]) == int(rc[1]):
            return float(m["win_rate"])
    return None


def _best(a: Dict[str, Any]) -> Tuple[Tuple[int, int], float]:
    bm = a.get("best_move")
    if isinstance(bm, (list, tuple)) and len(bm) == 2:
        rc = (int(bm[0]), int(bm[1]))
        r = _rate(a, rc)
        if r is not None:
            return rc, r
    m = max(a["moves"], key=lambda m: float(m["win_rate"]))
    return (int(m["row"]), int(m["col"])), float(m["win_rate"])


def _info(a: Dict[str, Any], rc: Sequence[int]) -> Optional[Dict[str, Any]]:
    return next((m for m in a.get("moves") or []
                 if int(m["row"]) == int(rc[0]) and int(m["col"]) == int(rc[1])), None)


def _theme(reasons: List[str]) -> str:
    text = " ".join(reasons)
    for word, theme in (("gagne tout de suite", "Victoire immédiate"), ("Bloque", "Défense"),
                        ("Double menace", "Double menace"), ("menace", "Menace"),
                        ("victoire prouvée", "Gain forcé"), ("Victoire prouvée", "Gain forcé"),
                        ("nulle", "Sauver la nulle")):
        if word in text:
            return theme
    return "Meilleur coup"


def puzzle_id(history: Sequence[Dict[str, Any]]) -> str:
    raw = ",".join(f"{int(h['row'])}{int(h['col'])}" for h in history)
    return "err-" + hashlib.sha1(raw.encode()).hexdigest()[:12]


def puzzles_from_game(history: Sequence[Dict[str, Any]], human_color: int = 1) -> List[Dict[str, Any]]:
    """Positions où le joueur `human_color` a joué nettement moins bien que le meilleur coup."""
    history = list(history)[:MAX_MOVES]
    out: List[Dict[str, Any]] = []
    eng = GameEngine()
    eng.reset()
    played_so_far: List[Dict[str, int]] = []
    for h in history:
        rc = (int(h["row"]), int(h["col"]))
        if eng.is_terminal():
            break
        st = eng.get_state()
        player = int(st.current_player)
        # dès le 2e coup du joueur : le tout premier coup n'est pas un puzzle intéressant
        if player == int(human_color) and len(played_so_far) >= 2:
            a = _analyze(eng)
            if a is not None:
                best_rc, best_wr = _best(a)
                played_wr = _rate(a, rc)
                if (played_wr is not None and best_rc != rc and best_wr >= MIN_BEST
                        and best_wr - played_wr >= MIN_GAP):
                    try:
                        reasons = explain_best(st.board, player, _last(eng), best_rc, _info(a, best_rc),
                                               bool(a.get("exact")))
                    except Exception:
                        reasons = []
                    out.append({
                        "id": puzzle_id(played_so_far),
                        "history": [dict(m) for m in played_so_far],
                        "player_to_move": player,
                        "move_number": len(played_so_far) + 1,
                        "played": {"row": rc[0], "col": rc[1]},
                        "played_win_rate": round(played_wr, 3),
                        "best_win_rate": round(best_wr, 3),
                        "exact": bool(a.get("exact")),
                        "theme": _theme(reasons),
                    })
        if rc not in eng.get_valid_actions():
            break
        eng.step(rc)
        played_so_far.append({"player": player, "row": rc[0], "col": rc[1]})
    return out


def check_mistake_move(history: Sequence[Dict[str, Any]], row: int, col: int,
                       reveal: bool = False) -> Dict[str, Any]:
    """Juge un essai sur un puzzle d'erreur. `reveal` : donner la solution et ses raisons."""
    eng = _replay(history)
    if eng.is_terminal():
        return {"correct": False, "reason": "Partie terminée"}
    st = eng.get_state()
    player = int(st.current_player)
    last = _last(eng)
    a = _analyze(eng)
    if a is None:
        return {"correct": False, "reason": "Analyse indisponible"}
    best_rc, best_wr = _best(a)
    exact = bool(a.get("exact"))
    out: Dict[str, Any] = {"best_win_rate": round(best_wr, 3)}
    if not reveal:
        if (row, col) not in eng.get_valid_actions():
            return {"correct": False, "reason": "Case non jouable"}
        wr = _rate(a, (row, col))
        out["win_rate"] = None if wr is None else round(wr, 3)
        ok = wr is not None and (best_wr - wr <= TOLERANCE or (row, col) == best_rc)
        out["correct"] = bool(ok)
        if not ok:
            try:
                out["reasons"] = explain_played(st.board, player, last, (row, col), None,
                                                _info(a, (row, col)), _info(a, best_rc), exact)
            except Exception:
                out["reasons"] = []
            if wr is not None and not any("%" in r for r in out["reasons"]):
                out["reasons"].append(f"Ce coup donne {round(wr * 100)} % (score attendu) ; "
                                      f"il existe un coup à {round(best_wr * 100)} %.")
            return out
    else:
        out["correct"] = False
    out["solution"] = {"row": best_rc[0], "col": best_rc[1]}
    try:
        out["explanation"] = explain_best(st.board, player, last, best_rc, _info(a, best_rc), exact)
    except Exception:
        out["explanation"] = []
    return out
