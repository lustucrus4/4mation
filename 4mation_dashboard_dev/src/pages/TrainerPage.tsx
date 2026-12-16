import { useEffect, useMemo, useRef } from "react";
import Board, { emptyBoard } from "../components/game/Board";
import WinBar from "../components/game/WinBar";
import GameOverOverlay from "../components/game/GameOverOverlay";
import EvalGraph from "../components/review/EvalGraph";
import MoveReasons from "../components/review/MoveReasons";
import MoveHistoryList from "../components/review/MoveHistoryList";
import MoveNavigator from "../components/review/MoveNavigator";
import Button from "../components/ui/Button";
import { Star } from "../components/ui/icons";
import {
  BackLink,
  ErrorNote,
  H2,
  Kicker,
  PageTitle,
  PlayerStrip,
  Section,
  StatusLine,
  ToolLayout,
} from "../components/ui/kit";
import { useGame } from "../hooks/useGame";
import { useLearningReview } from "../hooks/useLearningReview";
import { boardAt } from "../lib/boardReplay";
import { boardInteractionProps } from "../lib/boardInteraction";
import { classificationColor, classificationLabel } from "../lib/reviewLabels";
import { positionStatusHint } from "../lib/winRateDisplay";

const pct = (x: number) => `${Math.round(x * 100)} %`;

/** Partie guidée : chances par case, barre des chances, coup conseillé et relecture. */
export default function TrainerPage() {
  const game = useGame();
  const initRef = useRef(false);
  const { state, analysis, busy, mode } = game;

  const review = useLearningReview(state, analysis, busy);

  // L'entraîneur exige le mode apprentissage. On le réimpose à chaque fois que le mode
  // retombe ailleurs : au chargement, l'initialisation de useGame peut reprendre le mode de
  // l'ancienne session serveur (« standard » après une partie classique) APRÈS notre
  // passage en apprentissage. L'interface restait alors en classique : ni analyse, ni
  // barre, ni pourcentages, alors que le coach (côté serveur) répondait toujours.
  useEffect(() => {
    if (mode === "learning") {
      initRef.current = false;
      return;
    }
    if (initRef.current) return;
    initRef.current = true;
    void game.setMode("learning");
  }, [mode, game]);

  const history = state?.history ?? [];
  const liveCount = review.liveCount;

  const { board, lastMove } = useMemo(() => {
    if (!state) return { board: emptyBoard(), lastMove: null };
    if (review.isAtLive) {
      return { board: state.board, lastMove: state.last_move };
    }
    return boardAt(history, review.viewMoveIndex);
  }, [state, review.isAtLive, review.viewMoveIndex, history]);

  const displayAnalysis = review.viewedAnalysis ?? analysis;
  const boardUi = boardInteractionProps(state ?? undefined, { active: review.isAtLive });
  const viewingPast = !review.isAtLive;
  const stored = review.currentStored;

  const statusHint = positionStatusHint(displayAnalysis?.positionStatus);
  const coachNote =
    displayAnalysis?.afterProvenBlunder && displayAnalysis.positionStatus !== "proven_losing"
      ? "Après un coup perdant prouvé, les estimations suivantes sont plafonnées sous 5 %."
      : null;
  const note = !game.gameOverOverlay && review.isAtLive ? (statusHint ?? coachNote) : null;

  const handleCellClick = async ({ row, col }: { row: number; col: number }) => {
    if (!review.isAtLive) {
      await game.undoToMove(review.viewMoveIndex);
    }
    await game.playHuman(row, col);
  };

  const handleNewGame = () => {
    game.dismissGameOverOverlay();
    review.reset();
    void game.newGame("learning");
  };

  const showAdvice =
    !!displayAnalysis?.explanation?.length && !!state && !state.is_terminal && review.isAtLive;

  const head = (
    <>
      <BackLink to="/learn">Apprendre</BackLink>
      <Kicker className="mt-2">Apprendre</Kicker>
      <PageTitle>Entraîneur</PageTitle>
    </>
  );

  const main = (
    <>
      <PlayerStrip left={{ label: "Coach", player: 2 }} right={{ label: "Vous", player: 1 }} />
      <div className="mt-2.5">
        <Board
          board={board}
          playable={boardUi.playable}
          playColor={1}
          lastMove={lastMove}
          bestMove={
            displayAnalysis && (!state?.is_terminal || viewingPast) ? displayAnalysis.bestMove : null
          }
          rates={displayAnalysis?.rates}
          ratesExact={displayAnalysis?.exact}
          ratesProvenLoss={displayAnalysis?.ratesProvenLoss}
          thinking={busy && review.isAtLive}
          onCellClick={({ row, col }) => void handleCellClick({ row, col })}
        />
      </div>

      {game.gameOverOverlay && !viewingPast ? (
        <GameOverOverlay
          intro={game.gameOverOverlay}
          primaryAction={{ label: "Nouvelle partie", onClick: handleNewGame }}
        />
      ) : (
        <StatusLine
          sub={
            viewingPast
              ? "Les flèches parcourent la partie sans la modifier. Jouez sur le plateau pour repartir de ce coup."
              : undefined
          }
        >
          {viewingPast ? "Relecture de la partie" : game.message}
        </StatusLine>
      )}
      {game.error && <ErrorNote>{game.error}</ErrorNote>}

      <MoveNavigator
        moveIndex={review.viewMoveIndex}
        maxMove={liveCount}
        onChange={review.goToMove}
        disabled={busy || liveCount === 0}
        hideStart
      />

      {stored && (
        <>
          <p className="mt-4 text-[15px] text-tx2">
            <span className="font-mono text-dim">Coup {stored.index}</span> ·{" "}
            <span className="font-medium" style={{ color: classificationColor(stored.classification) }}>
              {classificationLabel(stored.classification)}
            </span>
            <span className="text-mut">
              {" "}
              · joué à <span className="font-mono">{pct(stored.winRatePlayed)}</span>, meilleur coup à{" "}
              <span className="font-mono">{pct(stored.winRateBest)}</span>
            </span>
          </p>
          <MoveReasons best={stored.bestMove} bestReasons={stored.bestReasons} title="Il fallait jouer" />
        </>
      )}

      {showAdvice && (
        <MoveReasons
          best={displayAnalysis!.bestMove}
          bestReasons={displayAnalysis!.explanation}
          title="Coup conseillé"
        />
      )}

      <WinBar
        winRateP1={displayAnalysis?.winRateP1 ?? 0.5}
        wdlP1={displayAnalysis?.wdlP1}
        label="Chances"
        source={displayAnalysis?.label ?? ""}
        exact={displayAnalysis?.exact ?? false}
        positionStatus={displayAnalysis?.positionStatus}
      />
      {note && <p className="mt-3 text-[15px] leading-normal text-mut">{note}</p>}

      {review.curve.length >= 2 && (
        <div className="mt-6">
          <EvalGraph
            graph={review.curve}
            marks={review.marks}
            maxMove={review.liveCount}
            currentMove={review.viewMoveIndex}
            onSelectMove={review.goToMove}
            p1Label="Vous"
            p2Label="Coach"
          />
        </div>
      )}
    </>
  );

  const side = (
    <>
      <p className="text-[17px] leading-normal text-tx2 lg:mt-3">
        Jouez contre le coach avec les chances de victoire sur chaque case. Vous jouez Rose et
        vous commencez.
      </p>

      <div className="mt-5 flex flex-wrap gap-2.5">
        <Button onClick={handleNewGame} disabled={busy}>
          Nouvelle partie
        </Button>
        <Button variant="secondary" onClick={() => void game.undo()} disabled={!game.canUndo}>
          Annuler le coup
        </Button>
      </div>

      <Section className="!mt-5">
        <H2>Lire le plateau</H2>
        <ul className="mt-2.5 flex flex-col gap-2 text-[15px] text-tx2">
          <li>
            <span className="inline-flex items-center gap-1 font-mono text-ok">
              <Star size={11} /> 63
            </span>{" "}
            : meilleur coup conseillé
          </li>
          <li>
            <span className="font-mono text-tx">47</span> : estimation du cerveau, en %
          </li>
          <li>
            <span className="font-mono text-ok">100</span> ou{" "}
            <span className="font-mono text-bad">0</span> : résultat prouvé par le solveur
          </li>
          <li>
            <span
              aria-hidden="true"
              className="mr-1.5 inline-block h-2 w-[26px] rounded-[3px] align-middle shadow-[0_0_0_2px_var(--color-ok)]"
            />
            barre cerclée de vert : chances prouvées
          </li>
        </ul>
      </Section>

      <Section className="!mt-5">
        <H2>Coups</H2>
        {review.historyMoves.length === 0 ? (
          <p className="mt-2.5 text-[15px] text-mut">Aucun coup joué.</p>
        ) : (
          <div className="max-h-[340px] overflow-y-auto">
            <MoveHistoryList
              moves={review.historyMoves}
              moveIndex={review.viewMoveIndex}
              humanColor={1}
              onSelectMove={review.goToMove}
            />
          </div>
        )}
      </Section>
    </>
  );

  return <ToolLayout head={head} main={main} side={side} />;
}
