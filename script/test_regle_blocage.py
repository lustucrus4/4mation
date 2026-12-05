"""Règle du joueur bloqué : sans aucun coup légal, plateau non plein, la partie est nulle.

Position tirée d'une partie réelle : Bleu joue le coin (6,0). Rouge doit jouer à côté,
tout est plein ; il peut alors jouer à côté d'un pion bleu, mais la seule case vide
(6,6) n'est entourée que de pions rouges.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "script")]

from game.game_logic import GameLogic  # noqa: E402
from game.game_state import GameState  # noqa: E402

HISTORY = [[1, 0, 5], [2, 1, 4], [1, 0, 4], [2, 0, 3], [1, 1, 2], [2, 0, 1], [1, 1, 1], [2, 2, 2], [1, 3, 1], [2, 3, 2], [1, 4, 2], [2, 3, 3], [1, 4, 3], [2, 5, 4], [1, 6, 5], [2, 6, 4], [1, 5, 5], [2, 4, 6], [1, 5, 6], [2, 4, 5], [1, 4, 4], [2, 3, 4], [1, 2, 5], [2, 1, 5], [1, 2, 4], [2, 1, 3], [1, 0, 2], [2, 1, 0], [1, 0, 0], [2, 4, 1], [1, 5, 1], [2, 6, 2], [1, 5, 2], [2, 5, 3], [1, 6, 3], [2, 0, 6], [1, 1, 6], [2, 2, 6], [1, 3, 5], [2, 3, 6], [1, 2, 3], [2, 2, 1], [1, 3, 0], [2, 2, 0], [1, 6, 1], [2, 5, 0], [1, 4, 0], [2, 6, 0]]


def main() -> int:
    logic = GameLogic(7, 7, 4)
    st = GameState(7, 7, 2)
    for i, (player, r, c) in enumerate(HISTORY):
        assert not st.is_terminal, f"partie finie trop tôt au coup {i}"
        assert st.current_player == player
        assert logic.apply_action(st, (r, c)), f"coup illégal {(r, c)}"
    assert int((st.board == 0).sum()) == 1, "une case doit rester vide"
    assert st.is_terminal, "le joueur bloqué doit terminer la partie"
    assert st.winner == 0, f"nulle attendue, vainqueur {st.winner}"
    print("[OK] joueur bloqué : partie nulle")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
