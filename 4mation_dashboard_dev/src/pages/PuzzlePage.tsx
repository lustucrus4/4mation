import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Board, { emptyBoard } from "../components/game/Board";
import GameOverOverlay from "../components/game/GameOverOverlay";
import RuleDiagram from "../components/learn/RuleDiagram";
import { puzzleUniqueWinDiagram } from "../components/learn/diagrams";
import Button from "../components/ui/Button";
import { Check } from "../components/ui/icons";
import {
  BackLink,
  ErrorNote,
  H2,
  Kicker,
  PageTitle,
  Pill,
  PlayerStrip,
  Section,
  StatusLine,
  ToolLayout,
  sideName,
} from "../components/ui/kit";
import { gameWords } from "../lib/winLine";
import { useGameOverOverlay } from "../hooks/useGameOverOverlay";
import {
  checkPackPuzzle,
  DIFFICULTY_LABELS,
  fetchPackPuzzle,
  fetchPackPuzzles,
  type PackPuzzle,
  type PackPuzzleSummary,
  type PuzzleMove,
} from "../lib/learnApi";
import { computeValidActions } from "../lib/validActions";

function boardFromHistory(history: PuzzleMove[]) {
  const board = emptyBoard();
  for (const h of history) {
    board[h.row][h.col] = h.player;
  }
  return board;
}

const DONE_KEY = "4mation.puzzlesSolved";

function loadDone(): Set<string> {
  try {
    const raw = JSON.parse(localStorage.getItem(DONE_KEY) ?? "[]");
    return new Set(Array.isArray(raw) ? raw.filter((x) => typeof x === "string") : []);
  } catch {
    return new Set();
  }
}

function humanStepCount(history: PuzzleMove[], setupLen: number) {
  return history.slice(setupLen).filter((m) => m.player === 1).length;
}

export default function PuzzlePage() {
  const [catalog, setCatalog] = useState<PackPuzzleSummary[]>([]);
  const [difficulty, setDifficulty] = useState<PackPuzzleSummary["difficulty"]>("easy");
  const [puzzle, setPuzzle] = useState<PackPuzzle | null>(null);
  const [sessionHistory, setSessionHistory] = useState<PuzzleMove[]>([]);
  const [playable, setPlayable] = useState<{ row: number; col: number }[]>([]);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [solved, setSolved] = useState(false);
  const [mistakes, setMistakes] = useState(0);
  const [wrongMove, setWrongMove] = useState<{ row: number; col: number; message: string } | null>(
    null
  );
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(loadDone);
  const {
    intro: gameOverOverlay,
    show: showGameOverOverlay,
    dismiss: dismissGameOverOverlay,
  } = useGameOverOverlay();
  const wasOutcomeRef = useRef<"idle" | "solved">("idle");

  const filtered = useMemo(
    () => catalog.filter((p) => p.difficulty === difficulty),
    [catalog, difficulty]
  );

  const setupLen = puzzle?.history.length ?? 0;
  const currentStep = puzzle ? humanStepCount(sessionHistory, setupLen) : 0;
  const totalSteps = puzzle?.min_moves ?? puzzle?.human_moves ?? 0;

  // Le plateau doit laisser jouer *tous* les coups légaux : s'appuyer sur le livre
  // d'ouvertures masquait des positions absentes et pouvait désactiver le coup gagnant.
  const refreshPlayable = useCallback((history: PuzzleMove[]) => {
    const board = boardFromHistory(history);
    const last = history.length ? history[history.length - 1] : null;
    setPlayable(
      computeValidActions(board, 1, last ? { row: last.row, col: last.col } : null)
    );
  }, []);

  const loadCatalog = useCallback(async () => {
    setError(null);
    try {
      const list = await fetchPackPuzzles();
      setCatalog(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Impossible de charger les puzzles");
      setCatalog([]);
    }
  }, []);

  const loadPuzzle = useCallback(
    async (id: string) => {
      dismissGameOverOverlay();
      wasOutcomeRef.current = "idle";
      setBusy(true);
      setFeedback(null);
      setSolved(false);
      setMistakes(0);
      setWrongMove(null);
      setError(null);
      try {
        const p = await fetchPackPuzzle(id);
        setPuzzle(p);
        setSessionHistory(p.history);
        await refreshPlayable(p.history);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Impossible de charger le puzzle");
        setPuzzle(null);
        setSessionHistory([]);
      } finally {
        setBusy(false);
      }
    },
    [refreshPlayable, dismissGameOverOverlay]
  );

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  useEffect(() => {
    if (!filtered.length) return;
    const currentInList = puzzle && filtered.some((p) => p.id === puzzle.id);
    if (!currentInList) {
      void loadPuzzle(filtered[0].id);
    }
  }, [filtered, puzzle, loadPuzzle]);

  const resetPuzzle = () => {
    if (!puzzle) return;
    dismissGameOverOverlay();
    wasOutcomeRef.current = "idle";
    setSessionHistory(puzzle.history);
    setSolved(false);
    setMistakes(0);
    setWrongMove(null);
    setFeedback(null);
    void refreshPlayable(puzzle.history);
  };

  const onCellClick = async (row: number, col: number) => {
    if (!puzzle || busy || solved) return;
    setBusy(true);
    setFeedback(null);
    setWrongMove(null);
    try {
      const res = await checkPackPuzzle(puzzle.id, sessionHistory, { row, col });
      if (!res.correct) {
        if (res.expected_step != null) {
          setMistakes((n) => n + 1);
          setWrongMove({ row, col, message: "Ce n'est pas le coup gagnant." });
        } else {
          setWrongMove({ row, col, message: res.reason ?? "Coup refusé." });
        }
        return;
      }

      const nextHistory = res.history ?? sessionHistory;
      setSessionHistory(nextHistory);
      await refreshPlayable(nextHistory);

      if (res.solved) {
        setSolved(true);
        setFeedback(null);
        setDone((prev) => {
          const next = new Set(prev).add(puzzle.id);
          localStorage.setItem(DONE_KEY, JSON.stringify([...next]));
          return next;
        });
        return;
      }

      const step = res.step ?? currentStep + 1;
      if (res.opponent_move) {
        setFeedback(`Coup ${step} sur ${totalSteps} trouvé. L'adversaire a répondu, à vous.`);
      } else {
        setFeedback(`Coup ${step} sur ${totalSteps} trouvé. Continuez.`);
      }
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Erreur");
    } finally {
      setBusy(false);
    }
  };

  const goToNextPuzzle = useCallback(() => {
    if (!puzzle || filtered.length <= 1) return;
    const idx = filtered.findIndex((p) => p.id === puzzle.id);
    const next = filtered[(idx + 1) % filtered.length];
    void loadPuzzle(next.id);
  }, [filtered, loadPuzzle, puzzle]);

  useEffect(() => {
    if (solved && wasOutcomeRef.current !== "solved") {
      wasOutcomeRef.current = "solved";
      showGameOverOverlay({
        result: "win",
        subtitle: "Suite gagnante trouvée.",
        opponentName: puzzle?.title ?? "Puzzle",
      });
      return;
    }
    if (!solved && wasOutcomeRef.current === "solved") {
      wasOutcomeRef.current = "idle";
      dismissGameOverOverlay();
    }
  }, [dismissGameOverOverlay, puzzle?.title, showGameOverOverlay, solved]);

  const board = boardFromHistory(sessionHistory);
  const lastMove =
    sessionHistory.length > 0
      ? {
          row: sessionHistory[sessionHistory.length - 1].row,
          col: sessionHistory[sessionHistory.length - 1].col,
        }
      : null;

  const me = puzzle?.player_to_move === 2 ? 2 : 1;
  const hasNext = filtered.length > 1 && !!puzzle;

  const head = (
    <>
      <BackLink to="/learn">Apprendre</BackLink>
      <Kicker className="mt-2">Apprendre</Kicker>
      <PageTitle>Puzzles</PageTitle>
    </>
  );

  const main = (
    <>
      <PlayerStrip
        left={{ label: puzzle ? puzzle.title : "Puzzle", player: me === 1 ? 2 : 1 }}
        right={{ label: `Vous jouez ${sideName(me)}`, player: me }}
      />
      <div className="mt-2.5">
        <Board
          board={board}
          playable={solved || busy ? [] : playable}
          playColor={me}
          lastMove={lastMove}
          invalidMove={wrongMove ? { row: wrongMove.row, col: wrongMove.col } : null}
          thinking={busy}
          onCellClick={({ row, col }) => void onCellClick(row, col)}
        />
      </div>

      {gameOverOverlay ? (
        <GameOverOverlay
          intro={{ ...gameOverOverlay, subtitle: "Suite gagnante trouvée." }}
          primaryAction={{
            label: hasNext ? "Puzzle suivant" : "Recommencer",
            onClick: () => {
              dismissGameOverOverlay();
              if (hasNext) goToNextPuzzle();
              else resetPuzzle();
            },
          }}
          secondaryAction={hasNext ? { label: "Recommencer", onClick: resetPuzzle } : undefined}
        />
      ) : wrongMove && !solved ? (
        <StatusLine
          tone="bad"
          sub={
            mistakes > 1
              ? `Rien n’a été joué. ${mistakes} essais manqués : cherchez un autre coup.`
              : "Rien n’a été joué : cherchez un autre coup."
          }
        >
          {wrongMove.message}
        </StatusLine>
      ) : (
        <StatusLine sub={feedback ?? undefined}>
          {puzzle
            ? `Trouvez le coup gagnant (${Math.min(currentStep + 1, totalSteps)} sur ${totalSteps})`
            : error
              ? "Puzzle indisponible"
              : "Chargement…"}
        </StatusLine>
      )}
      {error && <ErrorNote>{error}</ErrorNote>}

      <div className="mt-[18px] flex flex-wrap gap-2.5">
        <Button variant="secondary" onClick={resetPuzzle} disabled={busy || !puzzle}>
          Recommencer
        </Button>
        {hasNext && (
          <Button variant="secondary" disabled={busy} onClick={goToNextPuzzle}>
            Puzzle suivant
          </Button>
        )}
      </div>
    </>
  );

  const side = (
    <>
      <p className="text-[17px] leading-normal text-tx2 lg:mt-3">
        Trouvez la suite de coups qui force la victoire. L’adversaire répond tout seul entre
        chacun de vos coups.
      </p>

      <Section className="!mt-5">
        <H2>Difficulté</H2>
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Difficulté">
          {(["easy", "medium", "hard"] as const).map((d) => (
            <Pill key={d} active={difficulty === d} onClick={() => setDifficulty(d)}>
              {DIFFICULTY_LABELS[d]}
            </Pill>
          ))}
        </div>
      </Section>

      <Section className="!mt-5">
        <H2>Sélection</H2>
        {filtered.length ? (
          <ul className="mt-2.5 flex max-h-[236px] flex-col gap-0.5 overflow-y-auto">
            {filtered.map((p) => {
              const on = puzzle?.id === p.id;
              return (
                <li key={p.id}>
                  <button
                    type="button"
                    disabled={busy}
                    aria-current={on ? "true" : undefined}
                    onClick={() => void loadPuzzle(p.id)}
                    className={`flex min-h-11 w-full cursor-pointer items-center justify-between gap-3 rounded-md px-3 text-left text-base disabled:cursor-not-allowed ${
                      on
                        ? "bg-panel font-semibold shadow-[inset_2px_0_0_var(--color-rose)]"
                        : "text-tx2 hover:bg-hover"
                    }`}
                  >
                    <span className="min-w-0 truncate">{p.title}</span>
                    {done.has(p.id) && (
                      <span className="flex shrink-0 items-center gap-1.5 text-[13px] font-medium text-ok">
                        <Check size={13} />
                        Résolu
                      </span>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="mt-2.5 text-[15px] text-mut">
            {catalog.length || error ? "Aucun puzzle à ce niveau." : "Chargement…"}
          </p>
        )}
      </Section>

      {puzzle && (
        <Section className="!mt-5">
          <H2>Indice</H2>
          <dl className="mt-2.5 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-[15px]">
            <dt className="text-mut">Thème</dt>
            <dd>{gameWords(puzzle.theme)}</dd>
            <dt className="text-mut">Coups à trouver</dt>
            <dd className="font-mono">{totalSteps}</dd>
            <dt className="text-mut">Progression</dt>
            <dd className="font-mono">
              {Math.min(currentStep, totalSteps)} / {totalSteps}
            </dd>
            <dt className="text-mut">Essais manqués</dt>
            <dd className="font-mono">{mistakes}</dd>
          </dl>
        </Section>
      )}

      <Section className="!mt-5">
        <H2>Le but</H2>
        <div className="mt-3">
          <RuleDiagram {...puzzleUniqueWinDiagram} compact />
        </div>
      </Section>
    </>
  );

  return <ToolLayout head={head} main={main} side={side} />;
}
