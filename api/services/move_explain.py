"""Explications en clair d'un coup : pourquoi le meilleur coup est bon, pourquoi un coup est faible.

Raisons tirées du plateau (règles du jeu : 4 alignés ; on joue à côté du dernier coup adverse,
sinon à côté d'une pierre adverse) et de l'analyse (preuve de la tablebase, chances du cerveau) :

- gagne tout de suite ;
- bloque un alignement que l'adversaire allait compléter ;
- crée une menace, ou une double menace (deux cases gagnantes à la fois) ;
- ne laisse à l'adversaire que peu de cases (il doit jouer autour de votre pion) ;
- victoire / nulle prouvée, avec le nombre de coups quand la preuve le donne ;
- écart de chances avec le coup joué (cerveau).

Coordonnées affichées comme sur le site : (ligne, colonne) comptées à partir de 1.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

N = 7
_DIRS = ((0, 1), (1, 0), (1, 1), (1, -1))
_NEIGH = [(dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if dr or dc]


def cell(rc: Sequence[int]) -> str:
    return f"({int(rc[0]) + 1},{int(rc[1]) + 1})"


def _wins(board: np.ndarray, r: int, c: int, p: int) -> bool:
    """Le joueur p alignerait-il 4 en posant en (r, c) ?"""
    for dr, dc in _DIRS:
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


def _legal(board: np.ndarray, player: int, last: Optional[Tuple[int, int]]) -> List[Tuple[int, int]]:
    empty = board == 0
    if last is None:
        return [(int(r), int(c)) for r, c in zip(*np.nonzero(empty))]
    lr, lc = last
    near = [(lr + dr, lc + dc) for dr, dc in _NEIGH
            if 0 <= lr + dr < N and 0 <= lc + dc < N and empty[lr + dr, lc + dc]]
    if near:
        return near
    opp = 2 if player == 1 else 1
    out = set()
    for r, c in zip(*np.nonzero(board == opp)):
        for dr, dc in _NEIGH:
            rr, cc = r + dr, c + dc
            if 0 <= rr < N and 0 <= cc < N and empty[rr, cc]:
                out.add((int(rr), int(cc)))
    return sorted(out)


def _winning_cells(board: np.ndarray, p: int) -> List[Tuple[int, int]]:
    return [(int(r), int(c)) for r, c in zip(*np.nonzero(board == 0)) if _wins(board, int(r), int(c), p)]


def facts(board, player: int, last, move: Sequence[int]) -> Dict[str, Any]:
    """Ce que le coup `move` fait sur le plateau (sans moteur)."""
    b = np.asarray(board, dtype=np.int8)
    r, c = int(move[0]), int(move[1])
    opp = 2 if player == 1 else 1
    opp_threats_before = set(_winning_cells(b, opp))
    b2 = b.copy()
    b2[r, c] = player
    if _wins(b, r, c, player):
        return {"wins": True}
    replies = _legal(b2, opp, (r, c))
    opp_win_replies = [m for m in replies if _wins(b2, m[0], m[1], opp)]
    my_threats = _winning_cells(b2, player)
    return {
        "wins": False,
        "blocks": (r, c) in opp_threats_before,
        "replies": replies,
        "opp_win_replies": opp_win_replies,
        "my_threats": my_threats,
        "opp_blocked": not replies,
    }


def _proof_text(info: Optional[Dict[str, Any]]) -> Optional[str]:
    if not info or not info.get("exact", True):
        return None
    wr = info.get("win_rate")
    mate = info.get("mate_in")
    if wr is None:
        return None
    if wr >= 0.995:
        return f"victoire prouvée en {mate} coup{'s' if mate and mate > 1 else ''}" if mate else "victoire prouvée"
    if abs(wr - 0.5) < 0.01:
        return "nulle prouvée"
    if wr <= 0.005:
        return f"défaite prouvée en {mate} coup{'s' if mate and mate > 1 else ''}" if mate else "défaite prouvée"
    return None


def explain_best(board, player: int, last, move: Sequence[int],
                 info: Optional[Dict[str, Any]] = None, exact: bool = False) -> List[str]:
    """Raisons pour lesquelles `move` est un bon coup (du plus fort au plus faible)."""
    f = facts(board, player, last, move)
    if f["wins"]:
        return ["Aligne 4 pions : gagne tout de suite."]
    out: List[str] = []
    if f["blocks"]:
        out.append("Bloque l'alignement que l'adversaire allait compléter ici.")
    n = len(f["my_threats"])
    if f["opp_blocked"]:
        out.append("L'adversaire n'a plus aucune case jouable : la partie est nulle.")
    elif n >= 2 and not f["opp_win_replies"]:
        out.append(f"Double menace : vous gagnez ensuite en {' ou en '.join(cell(m) for m in f['my_threats'][:3])}"
                   " ; l'adversaire ne peut pas tout parer.")
    elif n == 1:
        t = f["my_threats"][0]
        if t not in f["replies"] and not f["opp_win_replies"]:
            out.append(f"Crée une menace en {cell(t)} que l'adversaire ne peut pas bloquer : "
                       "il doit jouer autour de votre pion.")
        else:
            out.append(f"Crée une menace : vous gagnez ensuite en {cell(t)} si l'adversaire ne la bloque pas.")
    if not f["opp_blocked"] and len(f["replies"]) <= 3:
        cells = ", ".join(cell(m) for m in f["replies"])
        out.append(f"L'adversaire doit jouer autour de votre pion : seulement {len(f['replies'])} "
                   f"case{'s' if len(f['replies']) > 1 else ''} ({cells}).")
    if f["opp_win_replies"]:
        out.append("Attention : l'adversaire peut quand même gagner en "
                   f"{cell(f['opp_win_replies'][0])} (tous les coups perdent ici).")
    proof = _proof_text(info) if exact else None
    if proof:
        out.append(proof[0].upper() + proof[1:] + " avec ce coup.")
    elif info and info.get("wdl"):
        w, d, l = info["wdl"]
        if w >= 0.5:
            out.append(f"Selon le cerveau : {round(w * 100)} % de victoire après ce coup.")
        elif d >= max(w, l):
            out.append(f"Selon le cerveau : tient la nulle ({round(d * 100)} %), {round(w * 100)} % de victoire.")
        else:
            out.append(f"Position difficile : c'est le coup qui résiste le mieux selon le cerveau "
                       f"({round(w * 100)} % de victoire, {round(d * 100)} % de nulle).")
    if not out:
        out.append("Coup le plus solide selon l'analyse, sans menace immédiate d'un côté ni de l'autre.")
    return out


def explain_played(board, player: int, last, played: Sequence[int], best: Optional[Sequence[int]],
                   played_info: Optional[Dict[str, Any]] = None, best_info: Optional[Dict[str, Any]] = None,
                   exact: bool = False) -> List[str]:
    """Pourquoi le coup joué est moins bon que le meilleur."""
    f = facts(board, player, last, played)
    if f["wins"]:
        return []
    out: List[str] = []
    if f["opp_win_replies"]:
        out.append(f"Laisse l'adversaire gagner tout de suite en {cell(f['opp_win_replies'][0])}.")
    if best is not None:
        fb = facts(board, player, last, best)
        if fb.get("wins"):
            out.append(f"Il y avait une victoire immédiate en {cell(best)}.")
        elif fb.get("blocks") and not f.get("blocks"):
            out.append(f"Il fallait bloquer en {cell(best)}.")
        elif len(fb.get("my_threats", [])) >= 2 and len(f.get("my_threats", [])) < 2:
            out.append(f"{cell(best)} créait une double menace.")
    if exact:
        p = _proof_text(played_info)
        b = _proof_text(best_info)
        if p and b and p != b:
            out.append(f"Avec ce coup : {p} ; avec {cell(best)} : {b}.")
    elif played_info and best_info and best is not None:
        pw, bw = played_info.get("win_rate"), best_info.get("win_rate")
        if pw is not None and bw is not None and bw - pw >= 0.03:
            out.append(f"Le cerveau passe de {round(bw * 100)} % (score attendu avec {cell(best)}) "
                       f"à {round(pw * 100)} % avec ce coup.")
    return out
