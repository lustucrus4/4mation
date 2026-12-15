import type { WdlP1 } from "../../lib/gameApi";
import {
  formatBarWinRate,
  type PositionStatus,
} from "../../lib/winRateDisplay";

interface WinBarProps {
  /** Probabilité de victoire du joueur 1 (0..1). */
  winRateP1: number;
  label?: string;
  source?: string;
  exact?: boolean;
  positionStatus?: PositionStatus;
  /** Chances X / nul / O : affiche la barre en 3 parties (sinon barre simple gain/perte). */
  wdlP1?: WdlP1 | null;
  leftLabel?: string;
  rightLabel?: string;
}

function pct(x: number): number {
  return Math.round(Math.max(0, Math.min(1, Number.isFinite(x) ? x : 0)) * 100);
}

/** Barre en 3 parties : rouge = joueur 1 gagne, gris = nul, bleu = joueur 2 gagne. */
function WdlBar({
  wdl,
  label,
  source,
  exact,
  leftLabel,
  rightLabel,
}: {
  wdl: WdlP1;
  label?: string;
  source?: string;
  exact: boolean;
  leftLabel: string;
  rightLabel: string;
}) {
  const total = wdl.p1 + wdl.draw + wdl.p2 || 1;
  const p1 = pct(wdl.p1 / total);
  const p2 = pct(wdl.p2 / total);
  const draw = Math.max(0, 100 - p1 - p2);
  const seg = (w: number) => ({ width: `${w}%` });
  const text = (w: number, s: string) => (w >= 9 ? s : "");
  return (
    <section className="mx-auto mt-4 w-full max-w-[560px]" aria-label="Chances de victoire, nul et défaite">
      <div className="mb-1.5 flex items-baseline justify-between text-sm">
        <span className="font-bold">{label ?? "Chances"}</span>
        <span className="text-xs text-white/60">{source ?? ""}</span>
      </div>
      <div
        className="relative flex h-6 overflow-hidden rounded-full border text-xs font-bold"
        style={{
          borderColor: exact ? "var(--color-exact)" : "rgba(255,255,255,0.2)",
          boxShadow: exact ? "0 0 14px rgba(123, 237, 159, 0.55)" : "none",
        }}
      >
        <div
          className="flex h-full items-center justify-start pl-2.5 transition-[width] duration-500 ease-out"
          style={{ ...seg(p1), background: "linear-gradient(135deg, #ff4757, #c44569)" }}
          title={`${leftLabel} gagne : ${p1} %`}
        >
          {text(p1, `${p1}%`)}
        </div>
        <div
          className="flex h-full items-center justify-center text-white/85 transition-[width] duration-500 ease-out"
          style={{ ...seg(draw), background: "linear-gradient(135deg, #747d8c, #57606f)" }}
          title={`Nul : ${draw} %`}
        >
          {text(draw, `${draw}%`)}
        </div>
        <div
          className="flex h-full items-center justify-end pr-2.5 transition-[width] duration-500 ease-out"
          style={{ ...seg(p2), background: "linear-gradient(135deg, #3742fa, #2f3542)" }}
          title={`${rightLabel} gagne : ${p2} %`}
        >
          {text(p2, `${p2}%`)}
        </div>
      </div>
      <div className="mt-1 flex justify-between text-[0.72rem] text-white/60">
        <span className="text-p1">
          {leftLabel} {p1} %
        </span>
        <span>Nul {draw} %</span>
        <span className="text-p2">
          {rightLabel} {p2} %
        </span>
      </div>
    </section>
  );
}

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
  if (wdlP1) {
    return (
      <WdlBar
        wdl={wdlP1}
        label={label ?? "Chances"}
        source={source}
        exact={exact}
        leftLabel={leftLabel}
        rightLabel={rightLabel}
      />
    );
  }
  const p1 = Math.max(0, Math.min(1, Number.isFinite(winRateP1) ? winRateP1 : 0.5));
  const displayPct = formatBarWinRate(p1, exact, positionStatus);
  const barPct =
    positionStatus === "proven_losing"
      ? 0
      : positionStatus === "proven_winning"
        ? 100
        : Math.round(p1 * 100);

  return (
    <section className="mx-auto mt-4 w-full max-w-[560px]" aria-label="Probabilité de victoire">
      <div className="mb-1.5 flex items-baseline justify-between text-sm">
        <span className="font-bold">{label ?? "Probabilité de victoire"}</span>
        <span className="text-xs text-white/60">{source ?? ""}</span>
      </div>
      <div
        className="relative h-6 overflow-hidden rounded-full border"
        style={{
          background: "linear-gradient(135deg, #3742fa, #2f3542)",
          borderColor: exact ? "var(--color-exact)" : "rgba(255,255,255,0.2)",
          boxShadow: exact ? "0 0 14px rgba(123, 237, 159, 0.55)" : "none",
        }}
      >
        <div
          className="h-full transition-[width] duration-500 ease-out"
          style={{
            width: `${barPct}%`,
            background: "linear-gradient(135deg, #ff4757, #c44569)",
          }}
        />
        <span className="absolute left-2.5 top-1/2 -translate-y-1/2 text-xs font-bold drop-shadow-[0_0_4px_rgba(0,0,0,0.85)]">
          {displayPct}
        </span>
        <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-xs font-bold drop-shadow-[0_0_4px_rgba(0,0,0,0.85)]">
          {positionStatus === "proven_losing"
            ? "100%"
            : positionStatus === "proven_winning"
              ? "0%"
              : `${100 - barPct}%`}
        </span>
      </div>
      <div className="mt-1 flex justify-between text-[0.72rem] text-white/60">
        <span className="text-p1">{leftLabel}</span>
        <span className="text-p2">{rightLabel}</span>
      </div>
    </section>
  );
}
