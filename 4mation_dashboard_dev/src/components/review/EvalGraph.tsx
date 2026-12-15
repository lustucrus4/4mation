import { useMemo, useState } from "react";
import type { WdlP1 } from "../../lib/gameApi";
import { classificationColor, classificationLabel } from "../../lib/reviewLabels";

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
const H = 160;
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
 * Chances au fil de la partie : trois bandes empilées (joueur 1 gagne / nul / joueur 2
 * gagne) aux couleurs de la barre, courbe du score attendu, segments prouvés soulignés en
 * vert, erreurs marquées d'un point, survol pour lire un coup, clic pour y aller.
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
    return { xs, w, yScore, p1Area, drawArea, p2Area, scoreLine, proven };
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
  const curY = interpolate(geo.xs, geo.yScore, curX);

  const visibleMarks = marks.filter((m) => MARKED.has(m.classification) && m.move_index <= maxIdx);

  const idxFromEvent = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    return Math.round(ratio * maxIdx);
  };

  return (
    <div className="rounded-xl border border-white/10 bg-black/20 p-3">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-2 text-xs text-white/60">
        <span className="text-p1">{p1Label} gagne</span>
        <span className="order-last w-full text-center sm:order-none sm:w-auto">
          {hover != null ? "Coup" : "Position"} {shown.move_index} ·{" "}
          <span className="text-p1">{pct(sw.p1)} %</span> ·{" "}
          <span className="text-white/80">nul {pct(sw.draw)} %</span> ·{" "}
          <span className="text-p2">{pct(sw.p2)} %</span>
          {shown.exact ? <span className="text-exact"> · prouvé</span> : null}
        </span>
        <span className="text-p2">{p2Label} gagne</span>
      </div>

      <div
        className="relative h-32 w-full cursor-pointer select-none sm:h-40"
        role="img"
        aria-label="Courbe des chances de victoire, nul et défaite au fil des coups"
        onMouseMove={(e) => setHover(idxFromEvent(e))}
        onMouseLeave={() => setHover(null)}
        onClick={(e) => onSelectMove(idxFromEvent(e))}
      >
        <svg
          viewBox={`0 0 ${W} ${H}`}
          preserveAspectRatio="none"
          className="absolute inset-0 h-full w-full overflow-hidden rounded-lg"
        >
          <defs>
            <linearGradient id="eg-p1" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#ff4757" stopOpacity="0.95" />
              <stop offset="1" stopColor="#c44569" stopOpacity="0.75" />
            </linearGradient>
            <linearGradient id="eg-p2" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#3742fa" stopOpacity="0.75" />
              <stop offset="1" stopColor="#2f3542" stopOpacity="0.95" />
            </linearGradient>
          </defs>
          <rect x="0" y="0" width={W} height={H} fill="rgba(255,255,255,0.03)" />
          <path className="eg-anim" d={geo.p2Area} fill="url(#eg-p2)" />
          <path className="eg-anim" d={geo.drawArea} fill="#57606f" fillOpacity="0.85" />
          <path className="eg-anim" d={geo.p1Area} fill="url(#eg-p1)" />
          <line x1="0" y1={H / 2} x2={W} y2={H / 2} stroke="rgba(255,255,255,0.35)" strokeDasharray="6 6" vectorEffect="non-scaling-stroke" />
          <path
            className="eg-anim"
            d={geo.scoreLine}
            fill="none"
            stroke="#ffffff"
            strokeWidth="2"
            vectorEffect="non-scaling-stroke"
            strokeLinejoin="round"
          />
          {geo.proven.map(([a, b], i) => (
            <line key={i} x1={a} x2={b} y1={H - 1.5} y2={H - 1.5} stroke="var(--color-exact)" strokeWidth="3" vectorEffect="non-scaling-stroke" />
          ))}
          <line x1={curX} x2={curX} y1="0" y2={H} stroke="#ffd700" strokeOpacity="0.7" strokeWidth="1" vectorEffect="non-scaling-stroke" />
          {hover != null && (
            <line x1={xOf(shown.move_index)} x2={xOf(shown.move_index)} y1="0" y2={H} stroke="#fff" strokeOpacity="0.4" strokeWidth="1" vectorEffect="non-scaling-stroke" />
          )}
        </svg>

        {/* points en HTML : ronds quelle que soit la largeur */}
        {visibleMarks.map((m) => {
          const x = xOf(m.move_index);
          const y = interpolate(geo.xs, geo.yScore, x);
          return (
            <span
              key={`m${m.move_index}`}
              title={`Coup ${m.move_index} : ${classificationLabel(m.classification)}`}
              className="pointer-events-none absolute h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border border-black/60"
              style={{ left: `${(x / W) * 100}%`, top: `${(y / H) * 100}%`, background: classificationColor(m.classification) }}
            />
          );
        })}
        <span
          className="pointer-events-none absolute h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-night bg-gold shadow-[0_0_8px_rgba(255,215,0,0.8)] transition-[left,top] duration-300"
          style={{ left: `${(curX / W) * 100}%`, top: `${(curY / H) * 100}%` }}
        />
      </div>

      <div className="mt-1 flex justify-between text-[0.7rem] text-white/45">
        <span>début</span>
        <span>
          <span className="mr-1 inline-block h-1 w-3 rounded bg-exact align-middle" /> prouvé ·{" "}
          <span className="mr-1 inline-block h-0.5 w-3 bg-white align-middle" /> score attendu
        </span>
        <span>coup {maxIdx}</span>
      </div>
    </div>
  );
}
