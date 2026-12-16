import { formatCellWinRate } from "../../lib/winRateDisplay";
import { findWinningCells } from "../../lib/winLine";
import { sideColor } from "../ui/kit";
import { Cross, Star } from "../ui/icons";

export type BoardMatrix = number[][];

export interface Move {
  row: number;
  col: number;
}

interface BoardProps {
  board: BoardMatrix;
  playable?: Move[];
  lastMove?: Move | null;
  bestMove?: Move | null;
  /** Dernier coup refusé (puzzles) : encadré en rouge orangé, avec une croix. */
  invalidMove?: Move | null;
  thinking?: boolean;
  /** Conservés pour les appelants ; les cases jouables sont désormais encadrées. */
  dimInvalid?: boolean;
  muteEmpty?: boolean;
  /** Taux de victoire par case "row,col" → 0..1 (mode apprentissage). */
  rates?: Record<string, number>;
  ratesExact?: boolean;
  /** Coup à défaite prouvée (exact) par case. */
  ratesProvenLoss?: Record<string, boolean>;
  /** Camp qui joue les cases encadrées (1 rose, 2 bleu). Par défaut : déduit du plateau. */
  playColor?: number;
  onCellClick?: (move: Move) => void;
}

function isSame(a: Move | null | undefined, r: number, c: number): boolean {
  return !!a && a.row === r && a.col === c;
}

/**
 * Largeur max du plateau : 572 px, mais aussi bornée par la hauteur de l'écran (portable,
 * téléphone en paysage) pour garder le plateau et le message de tour visibles sans défiler.
 * Plancher à 20rem pour rester jouable au doigt.
 */
const boardMaxWidth = "min(572px, max(20rem, calc(100dvh - 16rem)))";

function cellLabel(r: number, c: number, value: number, canPlay: boolean): string {
  const where = `Case ligne ${r + 1}, colonne ${c + 1}`;
  if (value === 1) return `${where} : cube rose`;
  if (value === 2) return `${where} : cube bleu`;
  return canPlay ? `${where} : vide, jouable` : `${where} : vide`;
}

export function emptyBoard(size = 7): BoardMatrix {
  return Array.from({ length: size }, () => Array.from({ length: size }, () => 0));
}

/** Camp au trait d'après le nombre de cubes (rose pose toujours le premier). */
function sideToMove(board: BoardMatrix): number {
  let a = 0;
  let b = 0;
  for (const row of board) for (const v of row) v === 1 ? a++ : v === 2 ? b++ : 0;
  return a <= b ? 1 : 2;
}

export default function Board({
  board,
  playable = [],
  lastMove,
  bestMove,
  invalidMove,
  thinking = false,
  rates,
  ratesExact = false,
  ratesProvenLoss,
  playColor,
  onCellClick,
}: BoardProps) {
  const cols = board[0]?.length ?? 7;
  const cellCount = board.length * cols;
  const playableSet = new Set(playable.map((m) => `${m.row},${m.col}`));
  // Premier coup : tout est jouable, inutile d'encadrer les 49 cases.
  const frame = playable.length > 0 && playable.length < cellCount;
  const frameColor = sideColor(playColor ?? sideToMove(board));
  const winSet = new Set(findWinningCells(board).map((m) => `${m.row},${m.col}`));

  return (
    <div
      className="board mx-auto w-full lg:mx-0"
      style={{
        gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))`,
        maxWidth: boardMaxWidth,
        pointerEvents: thinking ? "none" : "auto",
      }}
      role="group"
      aria-label="Plateau 7 par 7"
      aria-busy={thinking || undefined}
    >
      {board.map((rowArr, r) =>
        rowArr.map((value, c) => {
          const key = `${r},${c}`;
          const canPlay = playableSet.has(key) && value === 0;
          const rate = canPlay ? rates?.[key] : undefined;
          const provenLoss = canPlay ? ratesProvenLoss?.[key] : undefined;
          const best = isSame(bestMove, r, c);
          const last = isSame(lastMove, r, c);
          const wrong = isSame(invalidMove, r, c);
          // Vert et rouge orangé sont réservés aux résultats prouvés (gain ou défaite).
          const rateColor = best
            ? "var(--color-ok)"
            : provenLoss || (ratesExact && rate !== undefined && rate <= 0.005)
              ? "var(--color-bad)"
              : ratesExact && rate !== undefined && rate >= 0.995
                ? "var(--color-ok)"
                : "var(--color-tx)";

          return (
            <button
              key={key}
              type="button"
              className="board-cell"
              disabled={!canPlay}
              onClick={canPlay ? () => onCellClick?.({ row: r, col: c }) : undefined}
              aria-label={cellLabel(r, c, value, canPlay)}
            >
              {value !== 0 && (
                <span
                  className={`absolute inset-[7%] grid place-items-center rounded-[16%] ${last ? "cube-in" : ""}`}
                  style={{ background: sideColor(value) }}
                >
                  {best ? (
                    <span className="grid h-1/2 w-1/2 place-items-center text-ground">
                      <Star size={16} className="h-full w-full" />
                    </span>
                  ) : last ? (
                    <span className="h-1/5 w-1/5 rounded-[3px] bg-ground" />
                  ) : null}
                </span>
              )}
              {winSet.has(key) && (
                <span className="pointer-events-none absolute inset-[1%] rounded-[18%] shadow-[0_0_0_3px_#fff]" />
              )}
              {canPlay && frame && !wrong && (
                <span
                  className="pointer-events-none absolute inset-0 rounded-[inherit]"
                  style={{ boxShadow: `inset 0 0 0 2px ${frameColor}` }}
                />
              )}
              {wrong && (
                <span className="pointer-events-none absolute inset-0 grid place-items-center rounded-[inherit] text-bad shadow-[inset_0_0_0_2px_var(--color-bad)]">
                  {value === 0 && <Cross size={20} />}
                </span>
              )}
              {rate !== undefined ? (
                <span
                  className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center gap-0.5 font-mono text-[12px] font-medium leading-none sm:flex-row sm:gap-1 sm:text-[15px]"
                  style={{ color: rateColor }}
                >
                  {best && <Star size={11} />}
                  {formatCellWinRate(rate, ratesExact, provenLoss).replace("%", "")}
                </span>
              ) : (
                best &&
                value === 0 && (
                  <span className="pointer-events-none absolute inset-0 grid place-items-center text-ok">
                    <Star size={16} className="h-[38%] w-[38%]" />
                  </span>
                )
              )}
            </button>
          );
        })
      )}
    </div>
  );
}
