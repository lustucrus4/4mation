import type { MoveClassification } from "../../lib/accountApi";
import { classificationColor, classificationLabel } from "../../lib/reviewLabels";
import { SideSquare, Tag } from "../ui/kit";

export interface HistoryMoveItem {
  index: number;
  player: number;
  row: number;
  col: number;
  classification: MoveClassification;
  isHuman: boolean;
  /** Précision affichée (coups humains) ou taux joué en % (coach). */
  displayPercent: number | null;
}

interface MoveHistoryListProps {
  moves: HistoryMoveItem[];
  moveIndex: number;
  humanColor?: number;
  /** Nom de l'adversaire dans la liste (« Coach », « Difficile »…). */
  opponentLabel?: string;
  onSelectMove: (index: number) => void;
}

export default function MoveHistoryList({
  moves,
  moveIndex,
  humanColor = 1,
  opponentLabel = "Coach",
  onSelectMove,
}: MoveHistoryListProps) {
  return (
    <ol className="mt-2.5 flex flex-col gap-0.5">
      {moves.map((m, i) => {
        const on = moveIndex === i + 1;
        const verdict = m.classification !== "unknown";
        return (
          <li key={m.index}>
            <button
              type="button"
              onClick={() => onSelectMove(i + 1)}
              aria-current={on ? "true" : undefined}
              className={`grid min-h-11 w-full lg:min-h-9 cursor-pointer grid-cols-[30px_18px_minmax(0,1fr)_52px_auto] items-center gap-x-1 rounded-md px-2.5 text-left text-sm ${
                on ? "bg-panel shadow-[inset_2px_0_0_var(--color-rose)]" : "hover:bg-hover"
              }`}
            >
              <span className="font-mono text-dim">{m.index}</span>
              <SideSquare player={m.player} size={12} />
              <span className="truncate">{m.player === humanColor ? "Vous" : opponentLabel}</span>
              <span className="font-mono">
                ({m.row + 1},{m.col + 1})
              </span>
              <span className="min-w-[92px] text-right">
                {verdict && (
                  <Tag color={classificationColor(m.classification)}>
                    {classificationLabel(m.classification)}
                  </Tag>
                )}
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}
