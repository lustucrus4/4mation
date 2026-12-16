import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Board, { emptyBoard } from "../components/game/Board";
import GameOverOverlay from "../components/game/GameOverOverlay";
import Button from "../components/ui/Button";
import {
  ErrorNote,
  H2,
  Kicker,
  PageTitle,
  Pill,
  PlayerStrip,
  Section,
  SideSquare,
  StatusLine,
  ToolLayout,
} from "../components/ui/kit";
import { useGame } from "../hooks/useGame";
import { useAccount } from "../hooks/useAccount";
import { boardInteractionProps } from "../lib/boardInteraction";
import { ADAPTIVE_BOT_ID, hasAdaptiveElo, setAdaptiveElo } from "../lib/adaptive";

type SidePref = "rose" | "bleu" | "hasard";
const SIDE_KEY = "4mation.sidePref";

const SIDES: { id: SidePref; label: string; sub: string; player?: number }[] = [
  { id: "rose", label: "Rose", sub: "vous commencez", player: 1 },
  { id: "bleu", label: "Bleu", sub: "le cerveau commence", player: 2 },
  { id: "hasard", label: "Au hasard", sub: "tiré à chaque partie" },
];

function loadSidePref(current: number): SidePref {
  const v = localStorage.getItem(SIDE_KEY);
  if (v === "hasard") return "hasard";
  return current === 2 ? "bleu" : "rose";
}

export default function PlayPage() {
  const game = useGame();
  const navigate = useNavigate();
  const { authenticated, profile } = useAccount();
  const { state, busy, mode } = game;
  const initRef = useRef(false);
  const [sidePref, setSidePref] = useState<SidePref>(() => loadSidePref(game.humanColor));

  useEffect(() => {
    if (initRef.current) return;
    initRef.current = true;
    if (mode !== "standard") {
      void game.setMode("standard");
    }
  }, [mode, game]);

  // Niveau Adaptatif : un joueur connecté part de son Elo, s'il n'a pas encore d'estimation ici.
  useEffect(() => {
    if (authenticated && profile?.rating && !hasAdaptiveElo()) setAdaptiveElo(profile.rating.elo);
  }, [authenticated, profile]);

  const board = state?.board ?? emptyBoard();
  const me = game.humanColor;
  const boardUi = boardInteractionProps(state ?? undefined, { humanColor: me });
  const bot = game.bots.find((b) => b.id === game.selectedBotId);
  const history = state?.history ?? [];

  /** Lance une partie avec le camp voulu (changer de camp relance déjà une partie). */
  const startWith = (color: number) => {
    if (color !== me) game.setHumanColor(color);
    else void game.newGame("standard");
  };

  const chooseSide = (pref: SidePref) => {
    if (busy) return;
    setSidePref(pref);
    localStorage.setItem(SIDE_KEY, pref);
    if (pref === "hasard") startWith(Math.random() < 0.5 ? 1 : 2);
    else if ((pref === "rose" ? 1 : 2) !== me) game.setHumanColor(pref === "rose" ? 1 : 2);
  };

  const newGame = () => {
    game.dismissGameOverOverlay();
    if (sidePref === "hasard") startWith(Math.random() < 0.5 ? 1 : 2);
    else void game.newGame("standard");
  };

  const main = (
    <>
      <PlayerStrip
        left={{ label: `Cerveau${bot ? ` · ${bot.name}` : ""}`, player: me === 1 ? 2 : 1 }}
        right={{ label: "Vous", player: me }}
      />
      <div className="mt-2.5">
        <Board
          board={board}
          playable={boardUi.playable}
          playColor={me}
          lastMove={state?.last_move ?? null}
          thinking={busy}
          onCellClick={({ row, col }) => game.playHuman(row, col)}
        />
      </div>

      {game.gameOverOverlay ? (
        <GameOverOverlay
          intro={game.gameOverOverlay}
          primaryAction={{ label: "Nouvelle partie", onClick: newGame }}
          secondaryAction={
            game.gameOverOverlay.savedGameId
              ? {
                  label: "Analyser la partie",
                  onClick: () => navigate(`/analyze/${game.gameOverOverlay!.savedGameId}`),
                }
              : undefined
          }
        />
      ) : (
        <StatusLine
          sub={
            <span className="font-mono text-[13px]">
              {history.length ? `Coup ${history.length}` : "Nouvelle partie"}
            </span>
          }
        >
          {game.message}
        </StatusLine>
      )}
      {game.error && <ErrorNote>{game.error}</ErrorNote>}
    </>
  );

  const side = (
    <>
      <div className="hidden lg:block">
        <Kicker>Contre l’IA</Kicker>
        <PageTitle>Jouer</PageTitle>
      </div>
      <h1 className="sr-only lg:hidden">Jouer contre l’IA</h1>

      <Section className="!mt-0 border-t-0 !pt-0 lg:!mt-5 lg:border-t lg:!pt-[18px]">
        <H2>Adversaire</H2>
        <div className="mt-3 grid grid-cols-2 gap-2 min-[420px]:grid-cols-3" role="group" aria-label="Adversaire">
          {game.bots.map((b) => (
            <Pill
              key={b.id}
              active={b.id === game.selectedBotId}
              disabled={busy}
              onClick={() => game.setSelectedBotId(b.id)}
              className="w-full !px-2"
            >
              {b.name}
            </Pill>
          ))}
        </div>
        <p className="mt-3 min-h-[44px] text-[15px] leading-snug text-tx2">
          {bot?.description ? `${bot.description}.` : ""}
          {bot?.id === ADAPTIVE_BOT_ID ? ` Il joue en ce moment à environ ${game.adaptiveElo} Elo.` : ""}
        </p>
      </Section>

      <Section className="!mt-[18px]">
        <H2>Votre camp</H2>
        <div className="mt-3 grid grid-cols-3 gap-2" role="group" aria-label="Votre camp">
          {SIDES.map((s) => {
            const on = sidePref === s.id;
            return (
              <button
                key={s.id}
                type="button"
                aria-pressed={on}
                disabled={busy}
                onClick={() => chooseSide(s.id)}
                className={`flex min-h-16 w-full cursor-pointer flex-col items-start justify-center gap-0.5 rounded-md border px-3 py-2 text-left disabled:cursor-not-allowed disabled:opacity-45 ${
                  on ? "border-tx bg-panel" : "border-neut hover:border-mut hover:bg-hover"
                }`}
              >
                <span className="flex items-center gap-2 text-base font-semibold leading-tight">
                  {s.player ? <SideSquare player={s.player} /> : null}
                  {s.label}
                </span>
                <span className="text-[13px] leading-tight text-mut">{s.sub}</span>
              </button>
            );
          })}
        </div>
        <p className="mt-3 text-sm text-mut">
          Rose pose toujours le premier cube. Changer de camp lance une nouvelle partie.
          {sidePref === "hasard" ? ` Cette partie : vous jouez ${me === 1 ? "Rose" : "Bleu"}.` : ""}
        </p>
      </Section>

      <div className="mt-[22px] flex flex-wrap gap-2.5">
        <Button onClick={newGame} disabled={busy}>
          Nouvelle partie
        </Button>
        <Button variant="secondary" onClick={() => game.undo()} disabled={!game.canUndo}>
          Annuler le coup
        </Button>
        {state && state.current_player !== me && !state.is_terminal && !busy && (
          <Button variant="secondary" onClick={() => game.playAi()}>
            Faire jouer le cerveau
          </Button>
        )}
      </div>
      <p className="mt-4 text-sm leading-normal text-mut">
        Mode classique, sans aide. Pour jouer avec les pourcentages et le coach, passez par{" "}
        <Link to="/learn/trainer" className="text-tx underline underline-offset-2">
          l’entraîneur
        </Link>
        .
      </p>

      <Section className="!mt-5">
        <H2>Historique</H2>
        {history.length === 0 ? (
          <p className="mt-2.5 text-[15px] text-mut">Aucun coup joué.</p>
        ) : (
          <ol className="mt-2.5 flex max-h-[150px] flex-col gap-1 overflow-y-auto font-mono text-sm">
            {[...history].reverse().map((e) => (
              <li key={e.index} className="grid grid-cols-[44px_28px_96px_1fr] items-center">
                <span className="text-dim">#{e.index}</span>
                <SideSquare player={e.player} size={12} />
                <span>{e.player === me ? "Vous" : "Cerveau"}</span>
                <span>
                  ({e.row + 1}, {e.col + 1})
                </span>
              </li>
            ))}
          </ol>
        )}
      </Section>
    </>
  );

  return <ToolLayout main={main} side={side} />;
}
