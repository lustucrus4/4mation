import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import Board, { emptyBoard } from "../components/game/Board";
import Card from "../components/ui/Card";
import Button from "../components/ui/Button";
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
  const side = puzzle?.player_to_move === 2 ? "bleu" : "rouge";
  const finished = !!result?.correct || !!result?.solution;

  let status: string;
  if (!puzzle) {
    status = loading ? "Analyse de vos parties…" : "";
  } else if (result?.correct) {
    status = "Bien joué : c'est le bon coup !";
  } else if (result?.solution) {
    status = `La solution était ${cell(result.solution)}.`;
  } else if (result) {
    status = result.reason ?? "Ce n'est pas le bon coup.";
  } else {
    status = `Vous jouez ${side} : trouvez un meilleur coup que dans votre partie.`;
  }

  return (
    <div className="grid grid-cols-1 gap-6 md:grid-cols-[minmax(0,1fr)_300px] md:gap-8 lg:grid-cols-[minmax(0,1fr)_340px]">
      <header className="space-y-2 md:hidden">
        <Link to="/learn" className="inline-block py-2 text-sm text-white/60 hover:text-accent">
          ← Apprendre
        </Link>
        <h1 className="text-2xl font-black text-accent">Mes erreurs</h1>
      </header>

      <div>
        <Board
          board={board}
          playable={busy ? [] : playable}
          dimInvalid={!finished && !busy && !!puzzle}
          muteEmpty={busy || finished || !puzzle}
          lastMove={tried ?? (last ? { row: last.row, col: last.col } : null)}
          bestMove={result?.solution ?? null}
          invalidMove={tried && result && !result.correct && !result.solution ? tried : null}
          thinking={busy}
          onCellClick={({ row, col }) => void onCell(row, col)}
        />
        <p
          className={`mt-4 text-center text-lg font-semibold ${
            result && !result.correct && !result.solution ? "text-p1" : "text-accent"
          }`}
          aria-live="polite"
        >
          {status}
        </p>

        {puzzle && result && (
          <Card className="mt-3 !py-3">
            {!result.correct && !result.solution && result.reasons && result.reasons.length > 0 && (
              <MoveReasons playedReasons={result.reasons} />
            )}
            {result.solution && (
              <MoveReasons
                best={result.solution}
                bestReasons={result.explanation}
                title={result.correct ? "Pourquoi c'est le bon coup" : "La solution"}
              />
            )}
          </Card>
        )}

        <div className="mt-4 flex flex-wrap justify-center gap-2">
          {result && !finished && (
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
              Puzzle suivant
            </Button>
          )}
        </div>
      </div>

      <aside className="space-y-4">
        <div className="hidden space-y-2 md:block">
          <Link to="/learn" className="inline-block py-2 text-sm text-white/60 hover:text-accent">
            ← Apprendre
          </Link>
          <h1 className="text-2xl font-black text-accent">Mes erreurs</h1>
          <p className="text-sm text-white/70">
            Les positions de vos dernières parties où un coup nettement meilleur existait. Trouvez-le !
          </p>
        </div>

        {puzzle && (
          <Card>
            <h2 className="mb-2 text-sm font-bold uppercase tracking-wide text-white/60">
              Dans votre partie
            </h2>
            <ul className="space-y-1 text-sm text-white/75">
              <li>{puzzle.source}</li>
              <li>
                Coup {puzzle.move_number} : vous avez joué {cell(puzzle.played)} (
                {pct(puzzle.played_win_rate)})
              </li>
              <li>
                Il existait un coup à {pct(puzzle.best_win_rate)}
                {puzzle.exact ? " (prouvé)" : ""}
              </li>
              <li>Thème : {puzzle.theme}</li>
            </ul>
          </Card>
        )}

        <Card>
          <h2 className="mb-2 text-sm font-bold uppercase tracking-wide text-white/60">
            Puzzles ({items.length}){loading && total ? ` · analyse ${scanned}/${total}` : ""}
          </h2>
          {items.length ? (
            <ul className="max-h-64 space-y-1 overflow-y-auto text-sm">
              {items.map((p, i) => (
                <li key={p.id}>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => go(i)}
                    className={`min-h-10 w-full rounded px-2 py-2 text-left transition ${
                      i === index ? "bg-accent/20 text-accent" : "text-white/70 hover:bg-white/10"
                    }`}
                  >
                    {solved.has(p.id) ? "✓ " : ""}
                    {p.theme} · coup {p.move_number}
                    <span className="block text-xs text-white/45">{p.source}</span>
                  </button>
                </li>
              ))}
            </ul>
          ) : loading ? (
            <p className="text-sm text-white/60">Analyse de vos parties…</p>
          ) : (
            <p className="text-sm text-white/60">
              {total === 0
                ? "Aucune partie terminée pour l'instant. Jouez contre l'IA ou dans l'entraîneur, puis revenez ici."
                : "Aucune erreur nette dans vos dernières parties. Bravo !"}
            </p>
          )}
          {error && <p className="mt-2 text-sm text-p1">{error}</p>}
          {!authenticated && (
            <p className="mt-2 text-xs text-white/50">
              Sans compte, seules les parties jouées sur cet appareil sont utilisées.
            </p>
          )}
        </Card>
      </aside>
    </div>
  );
}
