import { useCallback, useEffect, useRef, useState } from "react";
import { ADAPTIVE_BOT_ID, apiBotId, getAdaptiveElo, updateAdaptiveElo } from "../lib/adaptive";
import { rememberGame } from "../lib/recentGames";
import {
  aiMove,
  analyze,
  ensureSession,
  getState,
  isSessionLost,
  listBots,
  playMove,
  resetGame,
  undoMove,
  undoTo,
  type Bot,
  type GameMode,
  type GameState,
  type SavedGameInfo,
  type WdlP1,
} from "../lib/gameApi";
import { gameStateToIntro } from "../lib/gameOverHelpers";
import { useGameOverOverlay } from "./useGameOverOverlay";

import {
  AFTER_PROVEN_LOSS_CAP,
  type PositionStatus,
} from "../lib/winRateDisplay";

const MCTS_BUDGET_MS = 600;
const BOT_KEY = "4mation_bot_id";
const COLOR_KEY = "4mation.humanColor";
const MODE_KEY = "4mation_mode";

export interface AnalysisView {
  winRateP1: number;
  /** Chances X / nul / O (barre en 3 parties), si la source les donne. */
  wdlP1?: WdlP1 | null;
  /** Raisons du meilleur coup (★). */
  explanation?: string[];
  label: string;
  exact: boolean;
  source: string;
  bestMove: { row: number; col: number } | null;
  /** Clé "row,col" → taux de victoire (0..1), pour le mode apprentissage. */
  rates: Record<string, number>;
  ratesProvenLoss: Record<string, boolean>;
  positionStatus: PositionStatus;
  /** Après un coup à défaite prouvée : estimations plafonnées. */
  afterProvenBlunder: boolean;
}

function loadMode(): GameMode {
  const m = localStorage.getItem(MODE_KEY);
  return m === "learning" ? "learning" : "standard";
}

function statusMessage(
  state: GameState,
  mode: GameMode,
  saved?: SavedGameInfo | null,
  me = 1
): string {
  let base: string;
  if (state.is_terminal) {
    if (!state.winner) base = "Match nul.";
    else if (state.winner === me) base = "Vous avez gagné.";
    else base = mode === "learning" ? "Le coach a gagné." : "Le cerveau a gagné.";
  } else if (state.current_player === me) {
    const count = state.valid_actions.length;
    base =
      count >= 49
        ? "À vous de jouer : posez votre premier cube où vous voulez"
        : "À vous de jouer sur une case encadrée";
  } else {
    base = mode === "learning" ? "Le coach réfléchit…" : "Le cerveau réfléchit…";
  }
  if (state.is_terminal && saved && typeof saved.elo_delta === "number") {
    const sign = saved.elo_delta >= 0 ? "+" : "";
    base += ` · Elo ${saved.elo_after} (${sign}${saved.elo_delta})`;
    window.dispatchEvent(new CustomEvent("4mation:game-saved"));
  }
  return base;
}

export function useGame() {
  const [state, setState] = useState<GameState | null>(null);
  const [bots, setBots] = useState<Bot[]>([]);
  const [selectedBotId, setSelectedBotIdState] = useState(
    () => localStorage.getItem(BOT_KEY) || "level_3"
  );
  const [mode, setModeState] = useState<GameMode>(loadMode);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("Chargement…");
  const [analysis, setAnalysis] = useState<AnalysisView | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [savedGame, setSavedGame] = useState<SavedGameInfo | null>(null);

  const {
    intro: gameOverOverlay,
    show: showGameOverOverlay,
    dismiss: dismissGameOverOverlay,
  } = useGameOverOverlay();

  const analysisToken = useRef(0);
  const afterProvenBlunderRef = useRef(false);
  const initStarted = useRef(false);
  const wasTerminalRef = useRef(false);
  const botsRef = useRef(bots);
  const modeRef = useRef(mode);
  const [adaptiveElo, setAdaptiveEloState] = useState(getAdaptiveElo);
  // Couleur du joueur contre l'IA (1 = rouge, joue en premier ; 2 = bleu). L'entraîneur reste en rouge.
  const [humanColor, setHumanColorState] = useState(() =>
    localStorage.getItem(COLOR_KEY) === "2" ? 2 : 1
  );
  const humanColorRef = useRef(humanColor);
  humanColorRef.current = humanColor;
  const me = useCallback(
    () => (modeRef.current === "standard" ? humanColorRef.current : 1),
    []
  );
  const botIdRef = useRef(selectedBotId);
  modeRef.current = mode;
  botIdRef.current = selectedBotId;
  botsRef.current = bots;

  const botIdForMode = useCallback(
    (m: GameMode) => (m === "standard" ? apiBotId(botIdRef.current) : undefined),
    []
  );

  const runAnalysis = useCallback(async (current: GameState) => {
    if (current.is_terminal) {
      const w = current.winner;
      setAnalysis({
        winRateP1: w === 1 ? 1 : w === 2 ? 0 : 0.5,
        label: "Partie terminée",
        exact: true,
        source: "",
        bestMove: null,
        rates: {},
        ratesProvenLoss: {},
        positionStatus: w === 1 ? "proven_winning" : w === 2 ? "proven_losing" : "proven_draw",
        wdlP1: { p1: w === 1 ? 1 : 0, draw: w === 1 || w === 2 ? 0 : 1, p2: w === 2 ? 1 : 0 },
        afterProvenBlunder: false,
      });
      return;
    }
    const token = ++analysisToken.current;
    try {
      const { analysis: a } = await analyze(MCTS_BUDGET_MS);
      if (token !== analysisToken.current) return;
      const exact = Boolean(a.exact);
      const positionStatus: PositionStatus = a.position_status ?? "estimated";
      const rates: Record<string, number> = {};
      const ratesProvenLoss: Record<string, boolean> = {};
      const capRates =
        afterProvenBlunderRef.current && !exact && positionStatus !== "proven_losing";

      for (const m of a.moves ?? []) {
        const key = `${m.row},${m.col}`;
        let wr = m.win_rate;
        if (capRates) {
          wr = Math.min(wr, AFTER_PROVEN_LOSS_CAP);
        }
        rates[key] = wr;
        if (m.proven_loss) {
          ratesProvenLoss[key] = true;
        }
      }

      if (positionStatus === "proven_losing") {
        afterProvenBlunderRef.current = true;
      } else if (exact) {
        afterProvenBlunderRef.current = false;
      }

      let winRateP1 = typeof a.win_rate_p1 === "number" ? a.win_rate_p1 : 0.5;
      if (capRates) {
        winRateP1 = Math.min(winRateP1, AFTER_PROVEN_LOSS_CAP);
      }
      if (positionStatus === "proven_losing") {
        winRateP1 = 0;
      }

      setAnalysis({
        winRateP1,
        // Estimations plafonnées après une erreur prouvée : la barre 3 parties n'en tient pas
        // compte, on retombe alors sur la barre simple.
        wdlP1: capRates ? null : (a.wdl_p1 ?? null),
        explanation: a.explanation ?? [],
        label: a.label || (exact ? "Exact (tablebase)" : "Estimation (moteur)"),
        exact,
        // WinBar affiche ce champ dans le coin de la barre : on y met l'étiquette
        // lisible, pas l'identifiant technique de la source.
        source: a.label || a.source || "",
        bestMove: Array.isArray(a.best_move)
          ? { row: a.best_move[0], col: a.best_move[1] }
          : null,
        rates,
        ratesProvenLoss,
        positionStatus,
        afterProvenBlunder: afterProvenBlunderRef.current,
      });
    } catch {
      if (token === analysisToken.current) {
        setAnalysis((prev) => (prev ? { ...prev, source: "analyse indisponible" } : prev));
      }
    }
  }, []);

  const opponentNameForMode = useCallback((m: GameMode) => {
    if (m === "learning") return "Coach";
    const bot = botsRef.current.find((b) => b.id === botIdRef.current);
    return bot?.name ?? "le cerveau";
  }, []);

  const applyState = useCallback(
    (next: GameState, saved?: SavedGameInfo | null) => {
      setState(next);
      if (saved) setSavedGame(saved);
      setMessage(statusMessage(next, modeRef.current, saved, me()));

      if (next.is_terminal && !wasTerminalRef.current) {
        if (modeRef.current === "standard" && botIdRef.current === ADAPTIVE_BOT_ID) {
          const w = next.winner;
          setAdaptiveEloState(updateAdaptiveElo(!w ? 0.5 : w === me() ? 1 : 0));
        }
        // gardée sur l'appareil pour les puzzles « Mes erreurs »
        rememberGame(next.history ?? [], me(), opponentNameForMode(modeRef.current));
        showGameOverOverlay(
          gameStateToIntro(next, {
            mode: modeRef.current,
            opponentName: opponentNameForMode(modeRef.current),
            savedGame: saved !== undefined ? saved : savedGame,
            humanColor: me(),
          })
        );
      } else if (!next.is_terminal) {
        dismissGameOverOverlay();
      }
      wasTerminalRef.current = next.is_terminal;

      // L'analyse (barre W/L, meilleur coup, taux par case) n'est utile qu'en
      // mode apprentissage. En classique, on joue « à l'aveugle » : pas d'aide.
      if (modeRef.current === "learning") {
        void runAnalysis(next);
      } else {
        analysisToken.current += 1; // invalide une analyse en vol éventuelle
        setAnalysis(null);
      }
    },
    [dismissGameOverOverlay, me, opponentNameForMode, runAnalysis, savedGame, showGameOverOverlay]
  );

  const newGame = useCallback(
    async (nextMode?: GameMode) => {
      const m = nextMode ?? modeRef.current;
      dismissGameOverOverlay();
      wasTerminalRef.current = false;
      afterProvenBlunderRef.current = false;
      setBusy(true);
      setMessage("Nouvelle partie…");
      setError(null);
      try {
        await ensureSession(m, botIdForMode(m));
        const color = m === "standard" ? humanColorRef.current : 1;
        const { state: s } = await resetGame(m, botIdForMode(m), color);
        setSavedGame(null);
        applyState(s);
        // Joueur en bleu : l'IA ouvre la partie.
        if (m === "standard" && color === 2 && !s.is_terminal && s.current_player === 1) {
          setMessage("Le cerveau réfléchit…");
          const ai = await aiMove(apiBotId(botIdRef.current));
          applyState(ai.state, ai.saved_game ?? undefined);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Erreur inconnue");
      } finally {
        setBusy(false);
      }
    },
    [applyState, botIdForMode, dismissGameOverOverlay]
  );

  const playHuman = useCallback(
    async (row: number, col: number) => {
      if (busy) return;
      const moveKey = `${row},${col}`;
      const cellRate = analysis?.rates[moveKey];
      if (
        analysis?.ratesProvenLoss[moveKey] ||
        (analysis?.exact && cellRate !== undefined && cellRate <= 0.005)
      ) {
        afterProvenBlunderRef.current = true;
      }
      setBusy(true);
      setMessage("Coup en cours…");
      setError(null);
      let finalState: GameState | null = null;
      let saved: SavedGameInfo | null | undefined = null;
      try {
        const res = await playMove(row, col);
        finalState = res.state;
        saved = res.saved_game;
        applyState(finalState, saved ?? undefined);

        if (modeRef.current === "standard" && !res.terminal && res.next_player !== me()) {
          setMessage("Le cerveau réfléchit…");
          try {
            const ai = await aiMove(apiBotId(botIdRef.current));
            finalState = ai.state;
            saved = ai.saved_game ?? saved;
          } catch {
            const ai = await aiMove(apiBotId(botIdRef.current));
            finalState = ai.state;
            saved = ai.saved_game ?? saved;
          }
        } else if (
          modeRef.current === "learning" &&
          !res.terminal &&
          res.state.current_player === 2 &&
          !res.coach_action
        ) {
          setError("Le coach n'a pas pu répondre. Utilisez Annuler ou Nouvelle partie.");
        }
      } catch (err) {
        if (isSessionLost(err)) {
          await newGame();
          return;
        }
        if (finalState && finalState.current_player !== me() && modeRef.current === "standard") {
          try {
            setMessage("Le cerveau réfléchit…");
            const ai = await aiMove(apiBotId(botIdRef.current));
            finalState = ai.state;
            saved = ai.saved_game ?? saved;
          } catch (aiErr) {
            setError(
              aiErr instanceof Error
                ? `Le cerveau n'a pas pu jouer : ${aiErr.message}`
                : "Le cerveau n'a pas pu jouer."
            );
          }
        } else {
          setError(err instanceof Error ? err.message : "Erreur inconnue");
        }
      } finally {
        setBusy(false);
        if (finalState) applyState(finalState, saved ?? undefined);
      }
    },
    [busy, applyState, newGame, analysis]
  );

  const playAi = useCallback(async () => {
    if (busy) return;
    setBusy(true);
    setMessage("Le cerveau réfléchit…");
    setError(null);
    try {
      const ai = await aiMove(apiBotId(botIdRef.current));
      applyState(ai.state, ai.saved_game ?? undefined);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur inconnue");
    } finally {
      setBusy(false);
    }
  }, [busy, applyState]);

  const undo = useCallback(async () => {
    if (busy) return;
    setBusy(true);
    setMessage("Annulation…");
    try {
      // Annule le coup coach + le coup humain en mode apprentissage.
      const count = modeRef.current === "learning" ? 2 : modeRef.current === "standard" ? 2 : 1;
      const { state: s } = await undoMove(count).catch(() => undoMove(1));
      afterProvenBlunderRef.current = false;
      applyState(s);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur inconnue");
    } finally {
      setBusy(false);
    }
  }, [busy, applyState]);

  const undoToMove = useCallback(
    async (moveIndex: number) => {
      if (busy) return;
      setBusy(true);
      setMessage("Navigation…");
      setError(null);
      try {
        const { state: s } = await undoTo(moveIndex);
        afterProvenBlunderRef.current = false;
        applyState(s);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Erreur inconnue");
      } finally {
        setBusy(false);
      }
    },
    [busy, applyState]
  );

  const setMode = useCallback(
    async (next: GameMode) => {
      setModeState(next);
      localStorage.setItem(MODE_KEY, next);
      await newGame(next);
    },
    [newGame]
  );

  const setHumanColor = useCallback(
    (c: number) => {
      const color = c === 2 ? 2 : 1;
      setHumanColorState(color);
      humanColorRef.current = color;
      localStorage.setItem(COLOR_KEY, String(color));
      void newGame("standard");
    },
    [newGame]
  );

  const setSelectedBotId = useCallback((id: string) => {
    setSelectedBotIdState(id);
    localStorage.setItem(BOT_KEY, id);
  }, []);

  useEffect(() => {
    if (initStarted.current) return;
    initStarted.current = true;
    (async () => {
      try {
        const { bots: list } = await listBots();
        setBots(list);
        // Si l'id de bot mémorisé n'existe plus (ancien schéma), on retombe sur
        // le niveau par défaut (intermédiaire) ou le premier disponible.
        const ids = new Set(list.map((b) => b.id));
        setSelectedBotIdState((prev) => {
          if (ids.has(prev)) return prev;
          const fallback =
            list.find((b) => b.id === "brain_2")?.id ??
            list.find((b) => b.id === "level_3")?.id ??
            list[0]?.id ??
            prev;
          localStorage.setItem(BOT_KEY, fallback);
          return fallback;
        });
      } catch {
        /* liste des bots indisponible */
      }
      try {
        await ensureSession(modeRef.current, botIdForMode(modeRef.current));
        const s = await getState();
        setModeState(s.mode);
        // Partie déjà finie (rechargement de la page) : ne pas la recompter.
        wasTerminalRef.current = s.is_terminal;
        applyState(s);
      } catch (err) {
        setError(err instanceof Error ? err.message : "API injoignable");
        setMessage("Impossible de joindre l'API.");
      }
    })();
  }, [applyState]);

  const canUndo = !!state && state.move_count > 0 && !state.is_terminal && !busy;

  return {
    state,
    bots,
    selectedBotId,
    setSelectedBotId,
    adaptiveElo,
    humanColor: mode === "standard" ? humanColor : 1,
    setHumanColor,
    mode,
    setMode,
    busy,
    message,
    analysis,
    savedGame,
    error,
    canUndo,
    newGame,
    playHuman,
    playAi,
    undo,
    undoToMove,
    gameOverOverlay,
    dismissGameOverOverlay,
  };
}
