import type { GameOverIntro } from "../components/game/GameOverOverlay";
import type { GameMode, GameState, SavedGameInfo } from "./gameApi";

export function gameStateToIntro(
  state: GameState,
  options: {
    mode: GameMode;
    opponentName: string;
    savedGame?: SavedGameInfo | null;
    /** Couleur du joueur (1 = rouge, par défaut). */
    humanColor?: number;
  }
): GameOverIntro {
  const me = options.humanColor ?? 1;
  const result: GameOverIntro["result"] = !state.winner
    ? "draw"
    : state.winner === me
      ? "win"
      : "loss";

  let subtitle = "Égalité parfaite.";
  if (result === "win") subtitle = "Belle partie !";
  else if (result === "loss") {
    subtitle =
      options.mode === "learning"
        ? "Le coach a remporté la partie."
        : "Dommage, retentez votre chance.";
  }

  const hasElo =
    options.savedGame?.elo_after != null && options.savedGame?.elo_delta != null;

  return {
    result,
    subtitle,
    opponentName: options.opponentName,
    eloAfter: options.savedGame?.elo_after,
    eloDelta: options.savedGame?.elo_delta,
    isGuest: hasElo ? false : undefined,
    savedGameId: options.savedGame?.game_id || undefined,
  };
}
