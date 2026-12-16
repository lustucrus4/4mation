import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft } from "./icons";

/** Couleur d'un camp : 1 = rose (joue en premier), 2 = bleu. */
export function sideColor(player: number | null | undefined): string {
  if (player === 1) return "var(--color-rose)";
  if (player === 2) return "var(--color-bleu)";
  return "var(--color-neut)";
}

/** Nom d'un camp, tel qu'on l'écrit dans l'interface. */
export function sideName(player: number | null | undefined): string {
  if (player === 1) return "Rose";
  if (player === 2) return "Bleu";
  return "";
}

/** Petite ligne en capitales au-dessus d'un titre. */
export function Kicker({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <p className={`text-sm font-medium uppercase tracking-[1.5px] text-mut ${className}`}>
      {children}
    </p>
  );
}

/** Titre de page : capitales larges, comme sur la boîte du jeu. */
export function PageTitle({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <h1
      className={`mt-2 break-words font-display text-[clamp(21px,5.6vw,28px)] uppercase leading-tight tracking-[1px] ${className}`}
    >
      {children}
    </h1>
  );
}

/** Intertitre discret en capitales. */
export function H2({
  children,
  className = "",
  id,
}: {
  children: ReactNode;
  className?: string;
  id?: string;
}) {
  return (
    <h2 id={id} className={`text-sm font-medium uppercase tracking-[1.5px] text-mut ${className}`}>
      {children}
    </h2>
  );
}

/** Bloc séparé du précédent par un filet. */
export function Section({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <section className={`mt-6 border-t border-line pt-[18px] ${className}`}>{children}</section>;
}

export function BackLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link
      to={to}
      className="inline-flex min-h-11 items-center gap-2 text-[15px] text-mut hover:text-tx"
    >
      <ArrowLeft size={14} />
      {children}
    </Link>
  );
}

/** Carré de couleur d'un camp. */
export function SideSquare({
  player,
  color,
  size = 14,
}: {
  player?: number | null;
  color?: string;
  size?: number;
}) {
  return (
    <span
      aria-hidden="true"
      className="inline-block shrink-0 rounded-[3px]"
      style={{ width: size, height: size, background: color ?? sideColor(player) }}
    />
  );
}

/** Étiquette : petit carré de couleur + libellé (verdict d'un coup, légende). */
export function Tag({ color, children }: { color: string; children: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-[13px] font-medium" style={{ color }}>
      <span aria-hidden="true" className="h-2 w-2 shrink-0 rounded-sm" style={{ background: color }} />
      {children}
    </span>
  );
}

/** Bouton à deux états (choix dans une rangée). */
export function Pill({
  active,
  className = "",
  children,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { active: boolean }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      className={`min-h-11 rounded-md border px-3.5 py-1.5 text-[15px] leading-tight transition-colors cursor-pointer disabled:cursor-not-allowed disabled:opacity-45 ${
        active
          ? "border-tx bg-tx font-semibold text-ground"
          : "border-neut font-medium text-tx hover:border-mut hover:bg-hover"
      } ${className}`}
      {...rest}
    >
      {children}
    </button>
  );
}

/** Bandeau au-dessus du plateau : adversaire à gauche, vous à droite. */
export function PlayerStrip({
  left,
  right,
}: {
  left: { label: ReactNode; player?: number | null };
  right: { label: ReactNode; player?: number | null };
}) {
  return (
    <div className="flex min-h-10 items-center justify-between gap-3 text-[15px]">
      <span className="flex min-w-0 items-center gap-2.5 text-mut">
        <SideSquare player={left.player} />
        <span className="truncate">{left.label}</span>
      </span>
      <span className="flex min-w-0 items-center gap-2.5 font-semibold">
        <span className="truncate">{right.label}</span>
        <SideSquare player={right.player} />
      </span>
    </div>
  );
}

/** Message d'état sous le plateau (à qui de jouer, résultat d'un essai…). */
export function StatusLine({
  children,
  sub,
  tone = "default",
}: {
  children: ReactNode;
  sub?: ReactNode;
  tone?: "default" | "bad" | "ok";
}) {
  const color = tone === "bad" ? "text-bad" : tone === "ok" ? "text-ok" : "text-tx";
  return (
    <div className="mt-4">
      <p className={`min-h-[27px] text-lg font-semibold leading-snug ${color}`} aria-live="polite">
        {children}
      </p>
      {sub ? <p className="mt-0.5 text-sm text-dim">{sub}</p> : null}
    </div>
  );
}

/** Message d'erreur technique (API injoignable…). */
export function ErrorNote({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="mt-3 rounded-md border border-bad px-3.5 py-2.5 text-[15px] text-bad">
      {children}
    </p>
  );
}

/** Chiffre clé encadré. */
export function StatBox({
  label,
  value,
  color,
}: {
  label: ReactNode;
  value: ReactNode;
  color?: string;
}) {
  return (
    <div className="min-w-0 rounded-lg border border-line px-4 py-3.5">
      <p className="text-[13px] uppercase leading-snug tracking-[1px] text-mut">{label}</p>
      <p className="mt-1 break-words font-mono text-[22px] font-medium leading-tight" style={{ color }}>
        {value}
      </p>
    </div>
  );
}

/** Onglets d'une section (souligné rose sur l'onglet courant). */
export function tabClass({ isActive }: { isActive: boolean }): string {
  return [
    "inline-flex min-h-11 items-center px-1 py-3 text-base",
    isActive
      ? "font-semibold text-tx shadow-[inset_0_-2px_0_var(--color-rose)]"
      : "font-medium text-mut hover:text-tx",
  ].join(" ");
}

/**
 * Mise en page « plateau + colonne ». Sur téléphone : titre, plateau, réglages.
 * Sur ordinateur : plateau à gauche, titre et réglages à droite.
 */
export function ToolLayout({
  head,
  main,
  side,
}: {
  head?: ReactNode;
  main: ReactNode;
  side: ReactNode;
}) {
  return (
    <div className="tool-layout">
      {head ? <div className="tool-head">{head}</div> : null}
      <div className="tool-main">{main}</div>
      <div className="tool-side">{side}</div>
    </div>
  );
}
