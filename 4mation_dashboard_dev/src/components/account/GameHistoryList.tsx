import { Link } from "react-router-dom";
import type { SavedGameSummary } from "../../lib/accountApi";
import { ArrowRight } from "../ui/icons";
import { SideSquare } from "../ui/kit";

const LEVELS: Record<number, string> = {
  1: "Facile",
  2: "Intermédiaire",
  3: "Difficile",
  4: "Hardcore",
  5: "Extrême",
  6: "Adaptatif",
};

function resultLabel(result: string): string {
  if (result === "win") return "Victoire";
  if (result === "loss") return "Défaite";
  return "Match nul";
}

function resultColor(result: string): string {
  if (result === "win") return "text-ok";
  if (result === "loss") return "text-bad";
  return "text-mut";
}

/** Nom de l'adversaire d'une partie enregistrée. */
export function opponentLabel(g: SavedGameSummary): string {
  if (g.game_mode === "online") return g.opponent_name ?? "Joueur en ligne";
  if (g.bot_id === "brain_auto") return "Cerveau · Adaptatif";
  const level = g.bot_level != null ? LEVELS[g.bot_level] : undefined;
  return level ? `Cerveau · ${level}` : "Cerveau";
}

function Row({ g }: { g: SavedGameSummary }) {
  const date = g.finished_at ? new Date(g.finished_at).toLocaleDateString("fr-FR") : null;
  return (
    <>
      <span className="min-w-0 flex-[1_1_200px]">
        <span className={`block text-[17px] font-semibold leading-tight ${resultColor(g.result)}`}>
          {resultLabel(g.result)}
        </span>
        <span className="mt-1 flex items-center gap-2 text-[15px] text-tx2">
          <SideSquare player={g.human_color ?? 1} size={12} />
          <span className="min-w-0 truncate">{opponentLabel(g)}</span>
        </span>
      </span>
      <span className="font-mono text-[13px] text-dim">
        {g.move_count} coups{date ? ` · ${date}` : ""}
      </span>
      <span className="min-w-[76px] text-right font-mono text-sm">
        {typeof g.elo_delta === "number" ? (
          <span className={g.elo_delta >= 0 ? "text-ok" : "text-bad"}>
            {g.elo_delta > 0 ? "+" : g.elo_delta < 0 ? "−" : ""}
            {Math.abs(g.elo_delta)} Elo
          </span>
        ) : null}
      </span>
    </>
  );
}

export default function GameHistoryList({
  games,
  emptyMessage,
  linkToReview = false,
}: {
  games: SavedGameSummary[];
  emptyMessage?: string;
  linkToReview?: boolean;
}) {
  if (!games.length) {
    return <p className="text-[15px] text-mut">{emptyMessage ?? "Aucune partie enregistrée."}</p>;
  }
  const rowClass = "flex flex-wrap items-center gap-x-5 gap-y-1.5 py-3.5";
  return (
    <ul className="border-t border-line">
      {games.map((g) => (
        <li key={g.id} className="border-b border-line">
          {linkToReview ? (
            <Link to={`/analyze/${g.id}`} className={`${rowClass} px-2 hover:bg-panel`}>
              <Row g={g} />
              <span className="text-mut">
                <ArrowRight size={15} />
              </span>
            </Link>
          ) : (
            <div className={rowClass}>
              <Row g={g} />
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}
