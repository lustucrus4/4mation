import { useCallback, useEffect, useRef, useState } from "react";
import type { GameOverIntro } from "../components/game/GameOverOverlay";

/** 0 : le panneau de fin de partie reste sous le plateau jusqu'à la partie suivante. */
export const GAME_OVER_OVERLAY_MS = 0;

export function useGameOverOverlay(autoDismissMs = GAME_OVER_OVERLAY_MS) {
  const [intro, setIntro] = useState<GameOverIntro | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (timerRef.current) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
    };
  }, []);

  const clearTimer = useCallback(() => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const dismiss = useCallback(() => {
    clearTimer();
    setIntro(null);
  }, [clearTimer]);

  const show = useCallback(
    (next: GameOverIntro) => {
      clearTimer();
      setIntro(next);
      // Partie enregistrée : on laisse la fenêtre ouverte pour ne pas faire rater « Analyser ».
      if (autoDismissMs > 0 && !next.savedGameId) {
        timerRef.current = setTimeout(() => {
          if (!mountedRef.current) return;
          setIntro(null);
          timerRef.current = null;
        }, autoDismissMs);
      }
    },
    [autoDismissMs, clearTimer]
  );

  return { intro, show, dismiss };
}
