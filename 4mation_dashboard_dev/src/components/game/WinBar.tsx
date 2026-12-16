import type { WdlP1 } from "../../lib/gameApi";
import { formatBarWinRate, type PositionStatus } from "../../lib/winRateDisplay";
import { H2 } from "../ui/kit";

interface WinBarProps {
  /** Probabilité de victoire du joueur 1 (0..1). */
  winRateP1: number;
  label?: string;
  source?: string;
  exact?: boolean;
  positionStatus?: PositionStatus;
  /** Chances rose / nul / bleu : barre en 3 parties (sinon barre simple gain/perte). */
  wdlP1?: WdlP1 | null;
  leftLabel?: string;
  rightLabel?: string;
}

function pct(x: number): number {
  return Math.round(Math.max(0, Math.min(1, Number.isFinite(x) ? x : 0)) * 100);
}

/**
 * Barre des chances : rose = joueur 1, gris violet = nul, bleu = joueur 2.
 * Un contour vert signale un résultat prouvé.
 */
export default function WinBar({
  winRateP1,
  label,
  source,
  exact = false,
  positionStatus,
  wdlP1,
  leftLabel = "Vous",
  rightLabel = "Coach",
}: WinBarProps) {
  let p1: number;
  let p2: number;
  let draw: number | null = null;
  let leftText: string;
  let rightText: string;

  if (wdlP1) {
    const total = wdlP1.p1 + wdlP1.draw + wdlP1.p2 || 1;
    p1 = pct(wdlP1.p1 / total);
    p2 = pct(wdlP1.p2 / total);
    draw = Math.max(0, 100 - p1 - p2);
    leftText = `${p1} %`;
    rightText = `${p2} %`;
  } else {
    const r = Math.max(0, Math.min(1, Number.isFinite(winRateP1) ? winRateP1 : 0.5));
    p1 =
      positionStatus === "proven_losing"
        ? 0
        : positionStatus === "proven_winning"
          ? 100
          : Math.round(r * 100);
    p2 = 100 - p1;
    leftText = formatBarWinRate(r, exact, positionStatus).replace("%", " %");
    rightText =
      positionStatus === "proven_losing"
        ? "100 %"
        : positionStatus === "proven_winning"
          ? "0 %"
          : `${p2} %`;
  }

  const title = [label ?? (wdlP1 ? "Chances" : "Probabilité de victoire"), source]
    .filter(Boolean)
    .join(" · ");
  const aria =
    draw != null
      ? `Chances : ${leftLabel} ${p1} pour cent, nul ${draw}, ${rightLabel} ${p2}`
      : `Chances : ${leftLabel} ${p1} pour cent, ${rightLabel} ${p2}`;
  const seg = "rounded-[3px] transition-[flex-grow] duration-500";

  return (
    <section className="mt-[18px] flex flex-col gap-2">
      <H2>{title}</H2>
      <div className="flex justify-between gap-2 font-mono text-[13px] text-mut">
        <span>
          {leftLabel} {leftText}
        </span>
        {draw != null && <span>nul {draw} %</span>}
        <span>
          {rightLabel} {rightText}
        </span>
      </div>
      <div
        role="img"
        aria-label={aria}
        className={`flex gap-[3px] ${exact ? "h-3.5 rounded p-0.5 shadow-[0_0_0_2px_var(--color-ok)]" : "h-2.5"}`}
      >
        <span className={`${seg} bg-rose`} style={{ flex: `${p1} 1 0` }} />
        {draw != null && <span className={`${seg} bg-neut`} style={{ flex: `${draw} 1 0` }} />}
        <span className={`${seg} bg-bleu`} style={{ flex: `${p2} 1 0` }} />
      </div>
    </section>
  );
}
