import { useCallback, useEffect, useState } from "react";
import Board, { emptyBoard } from "../components/game/Board";
import WinBar from "../components/game/WinBar";
import RuleDiagram from "../components/learn/RuleDiagram";
import { distinctFirstMovesDiagram } from "../components/learn/diagrams";
import Button from "../components/ui/Button";
import { Star } from "../components/ui/icons";
import {
  BackLink,
  ErrorNote,
  H2,
  Kicker,
  PageTitle,
  Section,
  StatusLine,
  ToolLayout,
  sideName,
} from "../components/ui/kit";
import { exploreOpening, type OpeningExplore } from "../lib/learnApi";

/** Nom lisible de la source d'une évaluation, pour la barre de probabilité. */
function sourceLabel(source?: string, exact?: boolean): string {
  if (source === "tablebase") return exact ? "valeur exacte du solveur" : "solveur";
  if (source === "opening_book") return exact ? "valeur prouvée" : "estimation du livre";
  if (source === "engine") return exact ? "valeur prouvée" : "estimation du cerveau";
  return source ?? "";
}

export default function OpeningExplorerPage() {
  const [moves, setMoves] = useState<{ row: number; col: number }[]>([]);
  const [data, setData] = useState<OpeningExplore | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (nextMoves: { row: number; col: number }[]) => {
    setBusy(true);
    setError(null);
    try {
      const res = await exploreOpening(nextMoves);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur");
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void refresh([]);
  }, [refresh]);

  const playMove = (row: number, col: number) => {
    if (busy || data?.is_terminal) return;
    const next = [...moves, { row, col }];
    setMoves(next);
    void refresh(next);
  };

  const undo = () => {
    if (busy || moves.length === 0) return;
    const next = moves.slice(0, -1);
    setMoves(next);
    void refresh(next);
  };

  const reset = () => {
    setMoves([]);
    void refresh([]);
  };

  const board = data?.board ?? emptyBoard();
  const continuations = data?.continuations ?? [];
  const playable = data?.is_terminal ? [] : continuations.map((c) => c.move);
  const rates: Record<string, number> = {};
  for (const c of continuations) {
    if (typeof c.win_rate === "number") {
      rates[`${c.move.row},${c.move.col}`] = c.win_rate;
    }
  }
  const bestMove =
    data?.best_move && Array.isArray(data.best_move)
      ? { row: data.best_move[0], col: data.best_move[1] }
      : null;
  const toMove = moves.length % 2 === 0 ? 1 : 2;

  const head = (
    <>
      <BackLink to="/learn">Apprendre</BackLink>
      <Kicker className="mt-2">Apprendre</Kicker>
      <PageTitle>Ouvertures</PageTitle>
    </>
  );

  const main = (
    <>
      <Board
        board={board}
        playable={playable}
        playColor={toMove}
        lastMove={data?.last_move ?? null}
        bestMove={bestMove}
        rates={Object.keys(rates).length ? rates : undefined}
        ratesExact={data?.book?.exact}
        thinking={busy}
        onCellClick={({ row, col }) => playMove(row, col)}
      />
      <StatusLine
        sub={
          <span className="font-mono text-[13px]">
            Coup {data?.move_count ?? 0}
            {data?.analysis_label ? ` · ${data.analysis_label}` : ""}
          </span>
        }
      >
        {data?.is_terminal
          ? "Partie terminée"
          : !data && !error
            ? "Chargement…"
            : `À ${sideName(toMove)} de jouer : choisissez une case`}
      </StatusLine>
      {error && <ErrorNote>{error}</ErrorNote>}

      <div className="mt-3.5 flex flex-wrap gap-2.5">
        <Button variant="secondary" onClick={undo} disabled={busy || moves.length === 0}>
          Retour
        </Button>
        <Button variant="secondary" onClick={reset} disabled={busy || moves.length === 0}>
          Réinitialiser
        </Button>
      </div>

      {data?.book && (
        <WinBar
          winRateP1={data.book.win_rate}
          label={data.book.exact ? "Position résolue" : "Position dans le livre"}
          source={sourceLabel(data.book.source, data.book.exact)}
          exact={data.book.exact}
          leftLabel="Rose"
          rightLabel="Bleu"
        />
      )}
    </>
  );

  const side = (
    <>
      <p className="text-[17px] leading-normal text-tx2 lg:mt-3">
        Jouez les coups des deux camps pour explorer le livre d’ouvertures. Chaque case affiche
        les chances de victoire, en %, du joueur qui la choisit.
      </p>

      <Section className="!mt-5">
        <H2>Continuations</H2>
        {continuations.length === 0 ? (
          <p className="mt-2.5 text-[15px] text-mut">Aucune continuation.</p>
        ) : (
          <ul className="mt-2.5 flex max-h-[320px] flex-col gap-1.5 overflow-y-auto">
            {continuations.map((c) => {
              const wr = typeof c.win_rate === "number" ? Math.round(c.win_rate * 100) : null;
              const best = bestMove?.row === c.move.row && bestMove?.col === c.move.col;
              return (
                <li key={`${c.move.row},${c.move.col}`}>
                  <button
                    type="button"
                    disabled={busy || !!data?.is_terminal}
                    onClick={() => playMove(c.move.row, c.move.col)}
                    className="flex min-h-11 w-full cursor-pointer items-center justify-between gap-3 rounded-md bg-panel px-3.5 text-left hover:bg-hover disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <span className="flex items-center gap-2 font-mono text-[15px]">
                      ({c.move.row + 1},{c.move.col + 1})
                      {best && (
                        <span className="text-ok">
                          <Star size={12} />
                        </span>
                      )}
                    </span>
                    <span className="font-mono text-sm text-mut">
                      {wr !== null ? `${wr} %` : "sans estimation"}
                      {c.in_book ? " · livre" : ""}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </Section>

      <Section className="!mt-5">
        <H2>Par où commencer</H2>
        <div className="mt-3">
          <RuleDiagram {...distinctFirstMovesDiagram} compact />
        </div>
      </Section>
    </>
  );

  return <ToolLayout head={head} main={main} side={side} />;
}
