import { useEffect, useRef } from "react";
import { Link, useNavigate } from "react-router-dom";
import Board, { emptyBoard } from "../components/game/Board";
import GameOverOverlay from "../components/game/GameOverOverlay";
import Card from "../components/ui/Card";
import Button from "../components/ui/Button";
import Select from "../components/ui/Select";
import { useGame } from "../hooks/useGame";
import { useAccount } from "../hooks/useAccount";
import { boardInteractionProps } from "../lib/boardInteraction";
import { ADAPTIVE_BOT_ID, hasAdaptiveElo, setAdaptiveElo } from "../lib/adaptive";

export default function PlayPage() {
  const game = useGame();
  const navigate = useNavigate();
  const { authenticated, profile } = useAccount();
  const { state, busy, mode } = game;
  const initRef = useRef(false);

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
  const colorName = (p: number) => (p === 1 ? "rouge" : "bleu");
  const boardUi = boardInteractionProps(state ?? undefined, { humanColor: me });
  const colorPicker = (
    <div className="flex gap-2" role="group" aria-label="Votre couleur">
      {[1, 2].map((c) => (
        <button
          key={c}
          type="button"
          disabled={busy}
          aria-pressed={me === c}
          onClick={() => me !== c && game.setHumanColor(c)}
          className={`min-h-10 flex-1 rounded-lg px-3 py-2 text-xs font-semibold transition ${
            me === c ? "bg-accent text-black" : "bg-white/10 text-white/70 hover:bg-white/20"
          }`}
        >
          <span
            className={`mr-1.5 inline-block h-2.5 w-2.5 rounded-full ${c === 1 ? "bg-p1" : "bg-p2"}`}
          />
          {c === 1 ? "Rouge (en premier)" : "Bleu (en second)"}
        </button>
      ))}
    </div>
  );
  const botOptions = game.bots.map((b) => ({
    value: b.id,
    label: b.id === ADAPTIVE_BOT_ID ? `${b.name} (≈ ${game.adaptiveElo} Elo)` : b.name,
    title: b.description,
  }));
  const eloBadge =
    authenticated && profile?.rating ? (
      <span className="rounded-full bg-accent/15 px-2.5 py-1 text-xs font-bold text-accent">
        {profile.rating.elo} Elo
      </span>
    ) : null;

  return (
    <div className="grid grid-cols-1 gap-6 md:grid-cols-[minmax(0,1fr)_280px] md:gap-8 lg:grid-cols-[minmax(0,1fr)_340px]">
      {/* Mobile : titre et choix de l'adversaire au-dessus du plateau */}
      <header className="space-y-3 md:hidden">
        <div className="flex items-baseline justify-between gap-2">
          <h1 className="text-2xl font-black text-accent">Jouer</h1>
          {eloBadge}
        </div>
        <Select
          id="bot-mobile"
          value={game.selectedBotId}
          disabled={busy}
          onChange={game.setSelectedBotId}
          aria-label="Adversaire IA"
          options={botOptions}
        />
        {colorPicker}
      </header>

      <div className="relative">
        <Board
          board={board}
          playable={boardUi.playable}
          dimInvalid={boardUi.dimInvalid}
          muteEmpty={boardUi.muteEmpty}
          lastMove={state?.last_move ?? null}
          thinking={busy}
          onCellClick={({ row, col }) => game.playHuman(row, col)}
        />

        {game.gameOverOverlay ? (
          <GameOverOverlay
            intro={game.gameOverOverlay}
            onDismiss={game.dismissGameOverOverlay}
            primaryAction={{
              label: "Nouvelle partie",
              onClick: () => {
                game.dismissGameOverOverlay();
                void game.newGame("standard");
              },
            }}
            secondaryAction={
              game.gameOverOverlay.savedGameId
                ? {
                    label: "Analyser la partie",
                    onClick: () => {
                      navigate(`/analyze/${game.gameOverOverlay!.savedGameId}`);
                    },
                  }
                : undefined
            }
          />
        ) : null}

        <p className="mt-4 text-center text-lg font-semibold text-accent" aria-live="polite">
          {game.gameOverOverlay ? null : game.message}
        </p>
        {game.error && (
          <p className="mt-2 text-center text-sm text-p1">{game.error}</p>
        )}
        {state && state.move_count > 0 && !state.is_terminal && (
          <p className="mt-1 text-center text-xs text-white/60">
            Coup {state.move_count} ·{" "}
            {state.current_player === me
              ? `à vous (${colorName(me)})`
              : `à l'IA (${colorName(state.current_player)})`}
          </p>
        )}
      </div>

      <aside className="space-y-4">
        <div className="hidden items-baseline justify-between gap-2 md:flex">
          <h1 className="text-2xl font-black text-accent">Jouer</h1>
          {eloBadge}
        </div>

        <Card className="hidden md:block">
          <label className="mb-1.5 block text-sm font-bold uppercase tracking-wide text-white/60" htmlFor="bot">
            Adversaire IA
          </label>
          <Select
            id="bot"
            value={game.selectedBotId}
            disabled={busy}
            onChange={game.setSelectedBotId}
            aria-label="Adversaire IA"
            options={botOptions}
          />
          <p className="mb-1.5 mt-4 block text-sm font-bold uppercase tracking-wide text-white/60">
            Votre couleur
          </p>
          {colorPicker}
          <p className="mt-3 text-xs text-white/60">
            Mode classique sans aide. Pour vous entraîner avec les % et le coach, utilisez{" "}
            <Link to="/learn/trainer" className="py-1 text-accent hover:underline">
              l&apos;entraîneur
            </Link>
            .
          </p>
        </Card>

        <div className="flex flex-wrap gap-2">
          <Button onClick={() => game.newGame("standard")} disabled={busy}>
            Nouvelle partie
          </Button>
          <Button variant="ghost" onClick={() => game.undo()} disabled={!game.canUndo}>
            Annuler
          </Button>
          {state && state.current_player !== me && !state.is_terminal && (
            <Button variant="secondary" onClick={() => game.playAi()} disabled={busy}>
              Coup de l&apos;IA
            </Button>
          )}
        </div>

        <Timeline history={state?.history ?? []} me={me} />
      </aside>
    </div>
  );
}

function Timeline({
  history,
  me,
}: {
  history: { index: number; player: number; row: number; col: number }[];
  me: number;
}) {
  if (!history.length) return null;
  return (
    <Card className="max-h-48 overflow-y-auto !p-3">
      <h2 className="mb-2 text-sm font-bold uppercase tracking-wide text-white/60">Historique</h2>
      <ol className="space-y-1 text-sm text-white/70">
        {history.map((e) => {
          const who = e.player === me ? "Vous" : "IA";
          return (
            <li key={e.index}>
              <span className="text-white/60">#{e.index}</span> {who} ({e.player === 1 ? "rouge" : "bleu"}) : ({e.row + 1}, {e.col + 1})
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
