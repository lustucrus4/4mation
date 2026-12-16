import { useEffect, useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import Board from "../components/game/Board";
import { opponentLabel } from "../components/account/GameHistoryList";
import {
  BackLink,
  ErrorNote,
  H2,
  Kicker,
  PageTitle,
  PlayerStrip,
  StatBox,
  Tag,
  ToolLayout,
} from "../components/ui/kit";
import { gameWords } from "../lib/winLine";
import ProgressBar from "../components/ui/ProgressBar";
import EvalGraph from "../components/review/EvalGraph";
import WinBar from "../components/game/WinBar";
import MoveReasons from "../components/review/MoveReasons";
import MoveNavigator from "../components/review/MoveNavigator";
import MoveHistoryList from "../components/review/MoveHistoryList";
import {
  fetchGameReviewStream,
  type GameReview,
  type ReviewMove,
  type SavedGameDetail,
} from "../lib/accountApi";
import { boardAt } from "../lib/boardReplay";
import {
  classificationColor,
  classificationLabel,
  natureLabel,
  phaseLabel,
} from "../lib/reviewLabels";

function resultLabel(result: string): string {
  if (result === "win") return "Victoire";
  if (result === "loss") return "Défaite";
  return "Match nul";
}

function fmtPct(value: number | null | undefined): string {
  return value == null ? "…" : `${value} %`;
}

const pct = (x: number) => `${Math.round(x * 100)} %`;
const cell = (m: { row: number; col: number }) => `(${m.row + 1},${m.col + 1})`;
const plural = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`;

const REVIEW_PHASES = ["opening", "middlegame", "endgame"] as const;

export default function GameReviewPage() {
  const { gameId } = useParams<{ gameId: string }>();
  const [moveIndex, setMoveIndex] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [game, setGame] = useState<SavedGameDetail | null>(null);
  const [review, setReview] = useState<GameReview | null>(null);
  const [progress, setProgress] = useState({ current: 0, total: 0 });

  useEffect(() => {
    if (!gameId) return;

    let cancelled = false;
    setLoading(true);
    setError(null);
    setGame(null);
    setReview(null);
    setProgress({ current: 0, total: 0 });
    setMoveIndex(0);

    fetchGameReviewStream(gameId, {
      onGame: (g) => {
        if (!cancelled) setGame(g);
      },
      onProgress: (current, total) => {
        if (!cancelled) setProgress({ current, total });
      },
    })
      .then((data) => {
        if (cancelled) return;
        setGame(data.game);
        setReview(data.review);
        setLoading(false);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Erreur inconnue");
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [gameId]);

  const moves = review?.moves ?? [];

  const { board, lastMove } = useMemo(
    () => boardAt(moves, moveIndex),
    [moves, moveIndex]
  );

  const currentMove = moveIndex > 0 ? moves[moveIndex - 1] : null;
  // Chances de la position affichée (après le coup `moveIndex`) = avant le coup suivant ;
  // après le dernier coup : l'issue réelle.
  const shownWdl =
    moveIndex < moves.length
      ? (moves[moveIndex]?.wdl_before_p1 ?? null)
      : (review?.final_wdl_p1 ?? null);
  const shownExact =
    moveIndex < moves.length ? Boolean(moves[moveIndex]?.exact) : shownWdl != null;
  const bestHighlight =
    currentMove?.best_move && moveIndex > 0
      ? { row: currentMove.best_move[0], col: currentMove.best_move[1] }
      : null;

  const opponent = game ? opponentLabel(game) : "";
  const shortOpp = game?.game_mode === "online" ? (game.opponent_name ?? "Adversaire") : "Cerveau";

  if (loading) {
    const hasProgress = progress.total > 0;
    return (
      <div className="mx-auto max-w-[620px] py-4">
        <BackLink to="/analyze">Vos parties</BackLink>
        <Kicker className="mt-2">Analyser</Kicker>
        <PageTitle>Revue de partie</PageTitle>
        {game ? (
          <p className="mt-3 text-[17px] text-mut">
            {resultLabel(game.result)} contre {opponent}
          </p>
        ) : null}
        <div className="mt-7">
          <ProgressBar
            value={hasProgress ? progress.current : 0}
            max={hasProgress ? progress.total : 100}
            label={
              hasProgress
                ? `Analyse du coup ${progress.current} sur ${progress.total}…`
                : "Préparation de l’analyse…"
            }
            indeterminate={!hasProgress}
          />
        </div>
        <p className="mt-4 text-[15px] leading-normal text-mut">
          Chaque coup est évalué par le solveur quand le résultat est prouvé, sinon par le
          cerveau. Une longue partie peut demander une minute.
        </p>
      </div>
    );
  }

  if (error || !review || !game) {
    return (
      <div className="mx-auto max-w-[620px] py-4">
        <BackLink to="/analyze">Vos parties</BackLink>
        <Kicker className="mt-2">Analyser</Kicker>
        <PageTitle>Revue de partie</PageTitle>
        <ErrorNote>
          Impossible de charger la revue de cette partie.{error ? ` ${error}` : ""}
        </ErrorNote>
      </div>
    );
  }

  const maxMove = moves.length;
  const abp = review.accuracy_by_phase;
  const summary = review.summary;
  const keyMoments = review.key_moments ?? [];
  const provenStats = review.proven_stats;
  const me = review.human_color;
  const p1Label = me === 1 ? "Vous" : shortOpp;
  const p2Label = me === 1 ? shortOpp : "Vous";
  const date = game.finished_at ? new Date(game.finished_at).toLocaleDateString("fr-FR") : null;
  const isError =
    !!currentMove && ["inaccuracy", "mistake", "blunder"].includes(currentMove.classification);

  const main = (
    <>
      <PlayerStrip
        left={{ label: opponent, player: me === 1 ? 2 : 1 }}
        right={{ label: "Vous", player: me }}
      />
      <div className="mt-2.5">
        <Board board={board} lastMove={lastMove} bestMove={bestHighlight} playable={[]} />
      </div>
      <MoveNavigator moveIndex={moveIndex} maxMove={maxMove} onChange={setMoveIndex} />

      {currentMove ? (
        <>
          <p className="mt-4 text-[15px] leading-normal text-tx2">
            <span className="font-mono text-dim">Coup {currentMove.index}</span> ·{" "}
            {currentMove.is_human ? "vous" : shortOpp} en{" "}
            <span className="font-mono">{cell(currentMove)}</span> ·{" "}
            <span className="font-medium" style={{ color: classificationColor(currentMove.classification) }}>
              {classificationLabel(currentMove.classification)}
            </span>
            <span className="text-mut">
              {currentMove.phase ? ` · ${phaseLabel(currentMove.phase).toLowerCase()}` : ""} · joué à{" "}
              <span className="font-mono">{pct(currentMove.win_rate_played)}</span>, meilleur coup à{" "}
              <span className="font-mono">{pct(currentMove.win_rate_best)}</span>
              {currentMove.nature && currentMove.nature !== "unknown"
                ? ` · ${(currentMove.nature_label ?? natureLabel(currentMove.nature)).toLowerCase()}`
                : ""}
            </span>
          </p>
          {currentMove.verdict && (
            <p className="mt-1.5 text-[15px] text-tx2">{gameWords(currentMove.verdict)}</p>
          )}
          <MoveReasons
            playedTitle={
              isError && currentMove.played_reasons?.length
                ? `${currentMove.is_human ? "Votre coup" : "Son coup"} · ${cell(currentMove)} · ${classificationLabel(currentMove.classification)}`
                : undefined
            }
            playedReasons={isError ? currentMove.played_reasons : undefined}
            playedColor={classificationColor(currentMove.classification)}
            best={currentMove.best_move}
            bestReasons={currentMove.best_reasons}
          />
        </>
      ) : (
        <p className="mt-4 text-[15px] text-mut">
          Position de départ. Avancez avec les flèches, ou choisissez un coup dans la liste.
        </p>
      )}

      {shownWdl && (
        <WinBar
          winRateP1={shownWdl.p1 + shownWdl.draw / 2}
          wdlP1={shownWdl}
          label="Chances dans cette position"
          source={shownExact ? "prouvé" : "estimé"}
          exact={shownExact}
          leftLabel={p1Label}
          rightLabel={p2Label}
        />
      )}

      <div className="mt-6">
        <EvalGraph
          graph={review.graph}
          marks={moves.map((m) => ({ move_index: m.index, classification: m.classification }))}
          maxMove={moves.length}
          p1Label={p1Label}
          p2Label={p2Label}
          currentMove={moveIndex}
          onSelectMove={setMoveIndex}
        />
      </div>
    </>
  );

  const side = (
    <>
      <H2>Coups</H2>
      <div className="max-h-[300px] overflow-y-auto lg:max-h-[640px]">
        <MoveHistoryList
          moves={moves.map((m: ReviewMove) => ({
            index: m.index,
            player: m.player,
            row: m.row,
            col: m.col,
            classification: m.classification,
            isHuman: m.is_human,
            displayPercent: m.is_human && m.accuracy != null ? m.accuracy : null,
          }))}
          moveIndex={moveIndex}
          humanColor={me}
          opponentLabel={shortOpp}
          onSelectMove={(idx) => setMoveIndex(idx)}
        />
      </div>
    </>
  );

  return (
    <div>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
        <div className="min-w-0">
          <BackLink to="/analyze">Vos parties</BackLink>
          <Kicker className="mt-2">
            {resultLabel(game.result)} contre {opponent}
            {game.game_mode === "online" && game.opponent_elo != null ? ` (${game.opponent_elo} Elo)` : ""}
            {date ? ` · ${date}` : ""}
          </Kicker>
          <PageTitle>Revue de partie</PageTitle>
        </div>
        <div className="grid w-full grid-cols-2 gap-3 sm:w-auto sm:min-w-[340px]">
          <StatBox label="Votre précision" value={fmtPct(review.human_accuracy)} />
          <StatBox label={`Précision · ${shortOpp}`} value={fmtPct(review.bot_accuracy)} />
        </div>
      </header>

      <ToolLayout main={main} side={side} />

      {(abp || summary || keyMoments.length > 0) && (
        <div className="mt-9 grid gap-x-10 gap-y-2 border-t border-line pt-1 lg:grid-cols-2">
          {abp && (
            <section className="pt-5">
              <H2>Précision par phase</H2>
              <table className="mt-3 w-full text-[15px]">
                <thead>
                  <tr className="text-left text-[13px] uppercase tracking-[1px] text-mut">
                    <th className="py-1.5 font-medium">Phase</th>
                    <th className="py-1.5 text-right font-medium">Vous</th>
                    <th className="py-1.5 text-right font-medium">{shortOpp}</th>
                  </tr>
                </thead>
                <tbody>
                  {REVIEW_PHASES.map((p) => (
                    <tr key={p} className="border-t border-line">
                      <td className="py-2 text-tx2">{phaseLabel(p)}</td>
                      <td className="py-2 text-right font-mono">{fmtPct(abp.human[p])}</td>
                      <td className="py-2 text-right font-mono text-mut">{fmtPct(abp.bot[p])}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {provenStats && (
                <p className="mt-3 text-sm leading-normal text-mut">
                  {plural(provenStats.proven_moves, "coup prouvé", "coups prouvés")},{" "}
                  {plural(provenStats.estimated_moves, "estimé", "estimés")}
                  {provenStats.proven_errors > 0
                    ? `, ${plural(provenStats.proven_errors, "faute prouvée", "fautes prouvées")}`
                    : ""}
                  {provenStats.missed_forced_wins > 0
                    ? `, ${plural(provenStats.missed_forced_wins, "gain forcé manqué", "gains forcés manqués")}`
                    : ""}
                  .
                </p>
              )}
            </section>
          )}
          {summary && (
            <section className="pt-5">
              <H2>Résumé</H2>
              <p className="mt-3 text-[17px] leading-relaxed text-tx2">{gameWords(summary.human.text)}</p>
              <p className="mt-2.5 text-[15px] leading-relaxed text-mut">{gameWords(summary.bot.text)}</p>
            </section>
          )}
          {keyMoments.length > 0 && (
            <section className="pt-5 lg:col-span-2">
              <H2>Moments clés</H2>
              <ol className="mt-3 grid gap-2 md:grid-cols-2">
                {keyMoments.map((km) => (
                  <li key={km.index}>
                    <button
                      type="button"
                      onClick={() => {
                        setMoveIndex(km.index);
                        window.scrollTo({ top: 0, behavior: "smooth" });
                      }}
                      aria-current={moveIndex === km.index ? "true" : undefined}
                      className={`flex min-h-[52px] w-full cursor-pointer flex-col items-start justify-center gap-0.5 rounded-lg border px-3.5 py-2 text-left ${
                        moveIndex === km.index ? "border-tx bg-panel" : "border-line hover:border-neut hover:bg-panel"
                      }`}
                    >
                      <span className="flex flex-wrap items-center gap-x-2.5 text-[15px]">
                        <span className="font-mono text-dim">Coup {km.index}</span>
                        <Tag color={classificationColor(km.classification)}>
                          {classificationLabel(km.classification)}
                        </Tag>
                      </span>
                      <span className="text-[15px] text-tx2">
                        {km.is_human ? "Vous jouez" : `${shortOpp} joue`}{" "}
                        <span className="font-mono">{cell(km)}</span>
                        {km.best_move ? (
                          <>
                            {" "}
                            au lieu de{" "}
                            <span className="font-mono">
                              ({km.best_move[0] + 1},{km.best_move[1] + 1})
                            </span>
                          </>
                        ) : null}
                        <span className="text-mut">
                          {" "}
                          · {phaseLabel(km.phase).toLowerCase()}
                          {km.nature !== "unknown" ? ` · ${natureLabel(km.nature).toLowerCase()}` : ""}
                        </span>
                      </span>
                    </button>
                  </li>
                ))}
              </ol>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
