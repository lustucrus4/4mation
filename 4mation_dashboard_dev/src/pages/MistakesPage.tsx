import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Board, { emptyBoard } from "../components/game/Board";
import Button from "../components/ui/Button";
import { Check } from "../components/ui/icons";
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
  sideName,
} from "../components/ui/kit";
import { gameWords } from "../lib/winLine";
import MoveReasons from "../components/review/MoveReasons";
import { useAccount } from "../hooks/useAccount";
import { fetchGame, fetchGames } from "../lib/accountApi";
import {
  checkMistakePuzzle,
  fetchMistakePuzzles,
  type MistakeCheck,
  type MistakePuzzle,
} from "../lib/learnApi";
import { loadRecentGames } from "../lib/recentGames";
import { computeValidActions } from "../lib/validActions";

/** Partie dont on tire des puzzles : sur ce navigateur ou enregistrée sur le compte. */
interface SourceGame {
  key: string;
  label: string;
  history: { row: number; col: number }[];
  humanColor: number;
}

interface Item extends MistakePuzzle {
  source: string;
}

const MAX_GAMES = 10;
const SOLVED_KEY = "4mation.mistakesSolved";

function loadSolved(): Set<string> {
  try {
    return new Set(JSON.parse(localStorage.getItem(SOLVED_KEY) ?? "[]") as string[]);
  } catch {
    return new Set();
  }
}

function boardOf(history: { player: number; row: number; col: number }[]) {
  const b = emptyBoard();
  for (const m of history) b[m.row][m.col] = m.player;
  return b;
}

const pct = (x: number) => `${Math.round(x * 100)} %`;
const cell = (m: { row: number; col: number }) => `(${m.row + 1},${m.col + 1})`;

export default function MistakesPage() {
  const { authenticated } = useAccount();
  const [items, setItems] = useState<Item[]>([]);
  const [scanned, setScanned] = useState(0);
  const [total, setTotal] = useState<number | null>(null);
  const [index, setIndex] = useState(0);
  const [result, setResult] = useState<MistakeCheck | null>(null);
  const [tried, setTried] = useState<{ row: number; col: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [solved, setSolved] = useState<Set<string>>(loadSolved);
  const [error, setError] = useState<string | null>(null);
  const runRef = useRef(0);

  const scan = useCallback(async () => {
    const run = ++runRef.current;
    setItems([]);
    setScanned(0);
    setTotal(null);
    setError(null);
    const games: SourceGame[] = [];
    const seen = new Set<string>();
    const add = (g: SourceGame) => {
      const id = g.history.map((m) => `${m.row}${m.col}`).join("");
      if (seen.has(id) || g.history.length < 4) return;
      seen.add(id);
      games.push(g);
    };
    if (authenticated) {
      try {
        const list = await fetchGames(MAX_GAMES);
        for (const s of list) {
          const d = await fetchGame(s.id);
          const date = s.finished_at ? new Date(s.finished_at).toLocaleDateString("fr-FR") : "";
          add({
            key: s.id,
            label: `Partie du ${date}`,
            history: d.history.map((m) => ({ row: m.row, col: m.col })),
            humanColor: d.human_color,
          });
        }
      } catch {
        /* compte indisponible : on garde les parties de l'appareil */
      }
    }
    for (const g of loadRecentGames()) {
      add({
        key: g.id,
        label: `Contre ${g.label}, le ${new Date(g.finished_at).toLocaleDateString("fr-FR")}`,
        history: g.history,
        humanColor: g.human_color,
      });
    }
    const chosen = games.slice(0, MAX_GAMES);
    if (runRef.current !== run) return;
    setTotal(chosen.length);
    for (const g of chosen) {
      try {
        const puzzles = await fetchMistakePuzzles(g.history, g.humanColor);
        if (runRef.current !== run) return;
        setItems((prev) => {
          const ids = new Set(prev.map((p) => p.id));
          return [...prev, ...puzzles.filter((p) => !ids.has(p.id)).map((p) => ({ ...p, source: g.label }))];
        });
      } catch (err) {
        setError(err instanceof Error ? err.message : "Analyse impossible");
      }
      if (runRef.current !== run) return;
      setScanned((n) => n + 1);
    }
  }, [authenticated]);

  useEffect(() => {
    void scan();
    return () => {
      runRef.current += 1;
    };
  }, [scan]);

  const puzzle = items[index] ?? null;
  const board = useMemo(() => {
    const b = boardOf(puzzle?.history ?? []);
    if (tried && puzzle) b[tried.row][tried.col] = puzzle.player_to_move;
    return b;
  }, [puzzle, tried]);
  const last = puzzle?.history.length ? puzzle.history[puzzle.history.length - 1] : null;
  const playable = useMemo(
    () =>
      puzzle && !result?.correct && !result?.solution
        ? computeValidActions(boardOf(puzzle.history), puzzle.player_to_move, last)
        : [],
    [puzzle, result, last]
  );

  const go = (i: number) => {
    setIndex(i);
    setResult(null);
    setTried(null);
  };

  const markSolved = (id: string) => {
    setSolved((prev) => {
      const next = new Set(prev).add(id);
      try {
        localStorage.setItem(SOLVED_KEY, JSON.stringify([...next].slice(-500)));
      } catch {
        /* ignore */
      }
      return next;
    });
  };

  const onCell = async (row: number, col: number) => {
    if (!puzzle || busy || result?.correct || result?.solution) return;
    setBusy(true);
    setTried({ row, col });
    try {
      const r = await checkMistakePuzzle(puzzle.history, { row, col });
      setResult(r);
      if (r.correct) {
        markSolved(puzzle.id);
        const why = await checkMistakePuzzle(puzzle.history, null, true);
        setResult({ ...r, solution: why.solution, explanation: why.explanation });
      }
    } catch (err) {
      setResult({ correct: false, reason: err instanceof Error ? err.message : "Erreur" });
    } finally {
      setBusy(false);
    }
  };

  const retry = () => {
    setResult(null);
    setTried(null);
  };

  const reveal = async () => {
    if (!puzzle) return;
    setBusy(true);
    try {
      setTried(null);
      setResult(await checkMistakePuzzle(puzzle.history, null, true));
    } finally {
      setBusy(false);
    }
  };

  const loading = total === null || scanned < total;
  const me = puzzle?.player_to_move === 2 ? 2 : 1;
  const finished = !!result?.correct || !!result?.solution;
  const failed = !!result && !result.correct && !result.solution;

  let status: string;
  let sub: string | undefined;
  if (!puzzle) {
    status = loading ? "Analyse de vos parties…" : "Rien à rejouer pour l’instant";
  } else if (result?.correct) {
    status = "Bien joué : c’est le bon coup";
  } else if (result?.solution) {
    status = `La solution était ${cell(result.solution)}`;
  } else if (result) {
    status = result.reason ? gameWords(result.reason) : "Ce n’est pas le bon coup";
    sub = "Réessayez, ou affichez la solution.";
  } else {
    status = "Trouvez un meilleur coup que dans votre partie";
    sub = `Vous jouez ${sideName(me)}, sur une case encadrée.`;
  }

  const head = (
    <>
      <BackLink to="/learn">Apprendre</BackLink>
      <Kicker className="mt-2">Apprendre</Kicker>
      <PageTitle>Mes erreurs</PageTitle>
    </>
  );

  const main = (
    <>
      <PlayerStrip
        left={{ label: puzzle ? puzzle.source : "Vos dernières parties", player: puzzle ? (me === 1 ? 2 : 1) : null }}
        right={{ label: puzzle ? `Vous jouez ${sideName(me)}` : "Vous", player: puzzle ? me : null }}
      />
      <div className="mt-2.5">
        <Board
          board={board}
          playable={busy ? [] : playable}
          playColor={me}
          lastMove={tried ?? (last ? { row: last.row, col: last.col } : null)}
          bestMove={result?.solution ?? null}
          invalidMove={tried && failed ? tried : null}
          thinking={busy}
          onCellClick={({ row, col }) => void onCell(row, col)}
        />
      </div>
      <StatusLine tone={failed ? "bad" : result?.correct ? "ok" : "default"} sub={sub}>
        {status}
      </StatusLine>

      {puzzle && result && (
        <MoveReasons
          playedTitle={failed && tried ? `Votre essai · ${cell(tried)}` : undefined}
          playedReasons={failed ? result.reasons : undefined}
          playedColor="var(--color-bad)"
          best={result.solution}
          bestReasons={result.solution ? result.explanation : undefined}
          title={result.correct ? "Pourquoi c’est le bon coup" : "Meilleur coup"}
        />
      )}

      <div className="mt-[18px] flex flex-wrap gap-2.5">
        {failed && (
          <Button onClick={retry} disabled={busy}>
            Réessayer
          </Button>
        )}
        {puzzle && !finished && (
          <Button variant="secondary" onClick={() => void reveal()} disabled={busy}>
            Voir la solution
          </Button>
        )}
        {items.length > 1 && (
          <Button
            variant={finished ? "primary" : "secondary"}
            onClick={() => go((index + 1) % items.length)}
            disabled={busy}
          >
            Position suivante
          </Button>
        )}
      </div>
    </>
  );

  const side = (
    <>
      <p className="text-[17px] leading-normal text-tx2 lg:mt-3">
        Les positions de vos dernières parties où un coup nettement meilleur existait. À vous de
        le trouver.
      </p>

      {puzzle && (
        <Section className="!mt-5">
          <H2>Dans votre partie</H2>
          <dl className="mt-2.5 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-[15px]">
            <dt className="text-mut">Partie</dt>
            <dd>{puzzle.source}</dd>
            <dt className="text-mut">Coup {puzzle.move_number}</dt>
            <dd>
              vous avez joué <span className="font-mono">{cell(puzzle.played)}</span>, à{" "}
              <span className="font-mono">{pct(puzzle.played_win_rate)}</span>
            </dd>
            <dt className="text-mut">Mieux</dt>
            <dd>
              un coup à <span className="font-mono">{pct(puzzle.best_win_rate)}</span>
              {puzzle.exact ? ", prouvé" : ""}
            </dd>
            <dt className="text-mut">Thème</dt>
            <dd>{gameWords(puzzle.theme)}</dd>
          </dl>
        </Section>
      )}

      <Section className="!mt-5">
        <div className="flex flex-wrap items-baseline justify-between gap-x-3">
          <H2>Positions à rejouer · {items.length}</H2>
          {loading && total ? (
            <span className="font-mono text-[13px] text-dim">
              analyse {scanned} / {total}
            </span>
          ) : null}
        </div>
        {items.length ? (
          <ul className="mt-2.5 flex max-h-[290px] flex-col gap-0.5 overflow-y-auto">
            {items.map((p, i) => {
              const on = i === index;
              return (
                <li key={p.id}>
                  <button
                    type="button"
                    disabled={busy}
                    aria-current={on ? "true" : undefined}
                    onClick={() => go(i)}
                    className={`flex min-h-[52px] w-full cursor-pointer items-center justify-between gap-3 rounded-md px-3 py-1.5 text-left disabled:cursor-not-allowed ${
                      on ? "bg-panel shadow-[inset_2px_0_0_var(--color-rose)]" : "hover:bg-hover"
                    }`}
                  >
                    <span className="min-w-0">
                      <span className={`block truncate text-base ${on ? "font-semibold" : "text-tx2"}`}>
                        {gameWords(p.theme)} · coup {p.move_number}
                      </span>
                      <span className="block truncate text-[13px] text-dim">{p.source}</span>
                    </span>
                    {solved.has(p.id) && (
                      <span className="flex shrink-0 items-center gap-1.5 text-[13px] font-medium text-ok">
                        <Check size={13} />
                        Trouvé
                      </span>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        ) : loading ? (
          <p className="mt-2.5 text-[15px] text-mut">Analyse de vos parties…</p>
        ) : (
          <p className="mt-2.5 text-[15px] leading-normal text-mut">
            {total === 0
              ? "Aucune partie terminée pour l’instant. Jouez contre l’IA ou avec l’entraîneur, puis revenez ici."
              : "Aucune erreur nette dans vos dernières parties."}
          </p>
        )}
        {error && <ErrorNote>{error}</ErrorNote>}
        {!authenticated && (
          <p className="mt-3 text-sm text-dim">
            Sans compte, seules les parties jouées sur cet appareil sont utilisées.
          </p>
        )}
      </Section>
    </>
  );

  return <ToolLayout head={head} main={main} side={side} />;
}
