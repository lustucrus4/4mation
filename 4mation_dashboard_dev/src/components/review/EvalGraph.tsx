import { useMemo, useState } from "react";
import type { WdlP1 } from "../../lib/gameApi";
import { classificationColor, classificationLabel } from "../../lib/reviewLabels";
import { H2, Tag } from "../ui/kit";

/** Un point = la position après `move_index` coups, vue du joueur 1. */
export interface EvalPoint {
  move_index: number;
  win_rate_p1: number;
  wdl_p1?: WdlP1 | null;
  /** Valeur prouvée (livre / tablebase) et non estimée. */
  exact?: boolean;
  player?: number;
}

/** Coup à signaler sur la courbe (erreurs, gaffes…). */
export interface EvalMark {
  move_index: number;
  classification: string;
}

interface EvalGraphProps {
  graph: EvalPoint[];
  currentMove: number;
  onSelectMove: (index: number) => void;
  marks?: EvalMark[];
  /** Dernier indice de coup de l'axe (défaut : dernier point). */
  maxMove?: number;
  p1Label?: string;
  p2Label?: string;
}

const W = 600;
const H = 120;
const MARKED = new Set(["inaccuracy", "mistake", "blunder"]);

function wdlOf(p: EvalPoint): WdlP1 {
  if (p.wdl_p1) {
    const t = p.wdl_p1.p1 + p.wdl_p1.draw + p.wdl_p1.p2 || 1;
    return { p1: p.wdl_p1.p1 / t, draw: p.wdl_p1.draw / t, p2: p.wdl_p1.p2 / t };
  }
  const r = Math.max(0, Math.min(1, p.win_rate_p1));
  return { p1: r, draw: 0, p2: 1 - r };
}

/** Courbe douce sans dépassement (interpolation monotone de Fritsch-Carlson). */
function monotone(xs: number[], ys: number[]): string {
  const n = xs.length;
  if (n === 0) return "";
  if (n === 1) return `L${xs[0]},${ys[0]}`;
  const d: number[] = [];
  for (let i = 0; i < n - 1; i++) d.push((ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i] || 1));
  const m: number[] = [d[0]];
  for (let i = 1; i < n - 1; i++) m.push(d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2);
  m.push(d[n - 2]);
  for (let i = 0; i < n - 1; i++) {
    if (d[i] === 0) {
      m[i] = 0;
      m[i + 1] = 0;
      continue;
    }
    const a = m[i] / d[i];
    const b = m[i + 1] / d[i];
    const s = a * a + b * b;
    if (s > 9) {
      const t = 3 / Math.sqrt(s);
      m[i] = t * a * d[i];
      m[i + 1] = t * b * d[i];
    }
  }
  let path = `L${xs[0]},${ys[0]}`;
  for (let i = 0; i < n - 1; i++) {
    const h = (xs[i + 1] - xs[i]) / 3;
    path += ` C${xs[i] + h},${ys[i] + m[i] * h} ${xs[i + 1] - h},${ys[i + 1] - m[i + 1] * h} ${xs[i + 1]},${ys[i + 1]}`;
  }
  return path;
}

/** Même courbe parcourue à l'envers (pour fermer une aire entre deux courbes). */
function reversePath(xs: number[], ys: number[]): string {
  const rx = [...xs].reverse();
  const ry = [...ys].reverse();
  return monotone(rx, ry);
}

function interpolate(xs: number[], ys: number[], x: number): number {
  if (x <= xs[0]) return ys[0];
  for (let i = 0; i < xs.length - 1; i++) {
    if (x <= xs[i + 1]) {
      const t = (x - xs[i]) / (xs[i + 1] - xs[i] || 1);
      return ys[i] + t * (ys[i + 1] - ys[i]);
    }
  }
  return ys[ys.length - 1];
}

const pct = (x: number) => Math.round(x * 100);

/**
 * Chances au fil de la partie : trois bandes empilées (rose gagne / nul / bleu gagne) aux
 * couleurs de la barre, segments prouvés soulignés en vert, erreurs marquées d'un point,
 * trait blanc sur le coup affiché, survol pour lire un coup, clic pour y aller.
 */
export default function EvalGraph({
  graph,
  currentMove,
  onSelectMove,
  marks = [],
  maxMove,
  p1Label = "Vous",
  p2Label = "IA",
}: EvalGraphProps) {
  const [hover, setHover] = useState<number | null>(null);

  const pts = useMemo(
    () => [...graph].sort((a, b) => a.move_index - b.move_index),
    [graph]
  );
  const maxIdx = Math.max(1, maxMove ?? 0, pts.length ? pts[pts.length - 1].move_index : 1);
  const xOf = (i: number) => (i / maxIdx) * W;

  const geo = useMemo(() => {
    const xs = pts.map((p) => xOf(p.move_index));
    const w = pts.map(wdlOf);
    const yTop = w.map((v) => v.p1 * H); // fin de la bande « joueur 1 gagne »
    const yMid = w.map((v) => (v.p1 + v.draw) * H); // fin de la bande « nul »
    const yScore = w.map((v) => (1 - (v.p1 + v.draw / 2)) * H); // score attendu, haut = joueur 1
    const last = xs[xs.length - 1];
    const first = xs[0];
    const p1Area = `M${first},0 ${monotone(xs, yTop)} L${last},0 Z`;
    const drawArea = `M${first},${yTop[0]} ${monotone(xs, yTop)} L${last},${yMid[yMid.length - 1]} ${reversePath(xs, yMid)} Z`;
    const p2Area = `M${first},${H} ${monotone(xs, yMid)} L${last},${H} Z`;
    const scoreLine = `M${first},${yScore[0]} ${monotone(xs, yScore)}`;
    // segments prouvés : entre deux points consécutifs tous deux exacts
    const proven: [number, number][] = [];
    for (let i = 0; i < pts.length - 1; i++) {
      if (pts[i].exact && pts[i + 1].exact) proven.push([xs[i], xs[i + 1]]);
    }
    return { xs, w, yTop, yScore, p1Area, drawArea, p2Area, scoreLine, proven };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pts, maxIdx]);

  if (pts.length < 2) return null;

  const nearest = (idx: number) =>
    pts.reduce((best, p) =>
      Math.abs(p.move_index - idx) < Math.abs(best.move_index - idx) ? p : best
    );
  const shownIdx = hover ?? currentMove;
  const shown = nearest(shownIdx);
  const sw = wdlOf(shown);
  const curX = xOf(Math.min(currentMove, maxIdx));

  const visibleMarks = marks.filter((m) => MARKED.has(m.classification) && m.move_index <= maxIdx);

  const idxFromEvent = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    return Math.round(ratio * maxIdx);
  };

  const present = new Set(visibleMarks.map((m) => m.classification));
  const hasProven = geo.proven.length > 0;

  return (
    <div>
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <H2>Chances au fil des coups</H2>
        <p className="font-mono text-[13px] text-mut">
          {hover != null ? "coup" : "position"} {shown.move_index} · {pct(sw.p1)} % · nul{" "}
          {pct(sw.draw)} % · {pct(sw.p2)} %{shown.exact ? " · prouvé" : ""}
        </p>
      </div>

      <div
        className="relative mt-2.5 h-[120px] w-full cursor-pointer select-none"
        role="img"
        aria-label="Courbe des chances de victoire, nul et défaite au fil des coups"
        onMouseMove={(e) => setHover(idxFromEvent(e))}
        onMouseLeave={() => setHover(null)}
        onClick={(e) => onSelectMove(idxFromEvent(e))}
      >
        <svg
          viewBox={`0 0 ${W} ${H}`}
          preserveAspectRatio="none"
          className="absolute inset-0 h-full w-full overflow-hidden rounded-md"
        >
          <rect x="0" y="0" width={W} height={H} fill="var(--color-neut)" />
          <path className="eg-anim" d={geo.p2Area} fill="var(--color-bleu)" />
          <path className="eg-anim" d={geo.drawArea} fill="var(--color-neut)" />
          <path className="eg-anim" d={geo.p1Area} fill="var(--color-rose)" />
          {geo.proven.map(([a, b], i) => (
            <line key={i} x1={a} x2={b} y1={H - 2} y2={H - 2} stroke="var(--color-ok)" strokeWidth="4" vectorEffect="non-scaling-stroke" />
          ))}
          <line x1={curX} x2={curX} y1="0" y2={H} stroke="#fff" strokeWidth="2" vectorEffect="non-scaling-stroke" />
          {hover != null && (
            <line x1={xOf(shown.move_index)} x2={xOf(shown.move_index)} y1="0" y2={H} stroke="#fff" strokeOpacity="0.5" strokeWidth="1" vectorEffect="non-scaling-stroke" />
          )}
        </svg>

        {/* points en HTML : ronds quelle que soit la largeur */}
        {visibleMarks.map((m) => {
          const x = xOf(m.move_index);
          const y = interpolate(geo.xs, geo.yTop, x);
          return (
            <span
              key={`m${m.move_index}`}
              title={`Coup ${m.move_index} : ${classificationLabel(m.classification)}`}
              className="pointer-events-none absolute h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-ground"
              style={{ left: `${(x / W) * 100}%`, top: `${(y / H) * 100}%`, background: classificationColor(m.classification) }}
            />
          );
        })}
      </div>

      <div className="mt-2 flex flex-wrap gap-x-[18px] gap-y-1.5">
        <Tag color="var(--color-rose)">{p1Label}</Tag>
        <Tag color="var(--color-dim)">Nul</Tag>
        <Tag color="var(--color-bleu)">{p2Label}</Tag>
        {(["inaccuracy", "mistake", "blunder"] as const)
          .filter((c) => present.has(c))
          .map((c) => (
            <Tag key={c} color={classificationColor(c)}>
              {classificationLabel(c)}
            </Tag>
          ))}
        {hasProven && <Tag color="var(--color-ok)">Résultat prouvé</Tag>}
      </div>
    </div>
  );
}
