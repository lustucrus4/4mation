import type { CSSProperties } from "react";
import { type CellValue, type HighlightKind } from "./ruleBoard";
import { sideColor } from "../ui/kit";
import { Cross, Star } from "../ui/icons";
import { gameWords } from "../../lib/winLine";

export * from "./ruleBoard";

export interface RuleDiagramProps {
  /** Matrice row-major : 0 vide, 1 rose, 2 bleu. */
  board: CellValue[][];
  /** Surbrillance par case "row,col". */
  highlights?: Record<string, HighlightKind>;
  /**
   * Texte court affiché au centre d'une case, par case "row,col" : ordre de coups
   * (1 2 3), repère de lecture (A, B) ou nombre. Un libellé prend la place de la croix.
   */
  labels?: Record<string, string>;
  /** Conservé pour le catalogue : l'alignement gagnant est cerclé case par case. */
  winLine?: [number, number][];
  caption?: string;
  /** Taille compacte pour plusieurs schémas côte à côte. */
  compact?: boolean;
}

/** Camp au trait d'après le nombre de cubes (rose pose toujours le premier). */
function sideToMove(board: CellValue[][], highlights: Record<string, HighlightKind>): number {
  // Un dernier coup marqué fait foi : c'est à l'autre camp de jouer.
  for (const [key, kind] of Object.entries(highlights)) {
    if (kind !== "last") continue;
    const [r, c] = key.split(",").map(Number);
    const v = board[r]?.[c];
    if (v === 1 || v === 2) return 3 - v;
  }
  let a = 0;
  let b = 0;
  for (const row of board) for (const v of row) v === 1 ? a++ : v === 2 ? b++ : 0;
  return a <= b ? 1 : 2;
}

/**
 * Schéma de plateau, dans le même langage que le plateau de jeu : case jouable encadrée
 * de la couleur du joueur, dernier cube marqué d'un point sombre, alignement gagnant
 * cerclé de blanc, meilleur coup en étoile verte, case refusée barrée.
 */
export default function RuleDiagram({
  board,
  highlights = {},
  labels = {},
  caption,
  compact = false,
}: RuleDiagramProps) {
  const cols = board[0]?.length ?? 7;
  const frameColor = sideColor(sideToMove(board, highlights));
  const text = caption ? gameWords(caption) : undefined;
  const boardStyle = {
    gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))`,
    ...(compact ? {} : { "--board-gap": "4px", "--board-pad": "9px", borderRadius: 12 }),
  } as CSSProperties;

  return (
    <figure className={compact ? "w-full max-w-[220px]" : "w-full max-w-[340px]"}>
      <div
        className={`board ${compact ? "board-mini" : ""}`}
        style={boardStyle}
        role="img"
        aria-label={text ?? "Schéma de plateau"}
      >
        {board.map((rowArr, r) =>
          rowArr.map((value, c) => {
            const key = `${r},${c}`;
            const hl = highlights[key];
            const label = labels[key];
            const frame =
              hl === "valid"
                ? frameColor
                : hl === "invalid"
                  ? "var(--color-bad)"
                  : hl === "focus"
                    ? "var(--color-tx)"
                    : hl === "best"
                      ? "var(--color-ok)"
                      : null;
            return (
              <div
                key={key}
                className="board-cell"
                style={compact ? undefined : { borderRadius: 6 }}
                aria-hidden="true"
              >
                {value !== 0 && (
                  <span
                    className="absolute inset-[7%] grid place-items-center rounded-[16%]"
                    style={{ background: sideColor(value) }}
                  >
                    {hl === "last" && !label && <span className="h-1/5 w-1/5 rounded-[2px] bg-ground" />}
                  </span>
                )}
                {hl === "win" && (
                  <span
                    className="absolute inset-[1%] rounded-[18%]"
                    style={{ boxShadow: `0 0 0 ${compact ? 1.5 : 2}px #fff` }}
                  />
                )}
                {frame && (
                  <span
                    className="absolute inset-0 rounded-[inherit]"
                    style={{
                      boxShadow: `inset 0 0 0 ${compact ? 1 : 1.5}px ${frame}`,
                      opacity: hl === "invalid" ? 0.8 : 1,
                    }}
                  />
                )}
                {label ? (
                  <span
                    className={`absolute inset-0 grid place-items-center font-mono font-medium leading-none ${
                      compact ? "text-[10px]" : "text-[13px]"
                    }`}
                    style={{
                      color: value !== 0 ? "var(--color-ground)" : hl === "best" ? "var(--color-ok)" : "var(--color-tx)",
                    }}
                  >
                    {label}
                  </span>
                ) : hl === "invalid" ? (
                  <span className="absolute inset-0 grid place-items-center text-bad">
                    <Cross size={compact ? 9 : 13} />
                  </span>
                ) : hl === "best" ? (
                  <span className="absolute inset-0 grid place-items-center text-ok">
                    <Star size={compact ? 10 : 15} />
                  </span>
                ) : null}
              </div>
            );
          })
        )}
      </div>
      {text && <figcaption className="mt-2 text-sm leading-snug text-mut">{text}</figcaption>}
    </figure>
  );
}
