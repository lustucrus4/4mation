import Button from "../ui/Button";
import { Cross } from "../ui/icons";

export interface GameOverIntro {
  result: "win" | "loss" | "draw";
  subtitle: string;
  opponentName: string;
  eloAfter?: number;
  eloDelta?: number;
  isGuest?: boolean;
  savedGameId?: string;
}

export interface GameOverPrimaryAction {
  label: string;
  onClick: () => void;
}

interface GameOverOverlayProps {
  intro: GameOverIntro;
  onDismiss?: () => void;
  primaryAction?: GameOverPrimaryAction;
  secondaryAction?: GameOverPrimaryAction;
}

const TITLES = { win: "Victoire", loss: "Défaite", draw: "Match nul" } as const;

/**
 * Fin de partie : panneau posé sous le plateau (il ne le recouvre pas, l'alignement
 * gagnant reste visible).
 */
export default function GameOverOverlay({
  intro,
  onDismiss,
  primaryAction,
  secondaryAction,
}: GameOverOverlayProps) {
  const title = TITLES[intro.result];
  const delta = intro.eloDelta;
  const hasElo = !intro.isGuest && delta != null && intro.eloAfter != null;

  return (
    <div
      className="panel-in relative mt-3.5 rounded-[10px] border border-tx px-[22px] py-[18px]"
      role="status"
      aria-live="polite"
      aria-label={`${title} contre ${intro.opponentName}`}
    >
      {onDismiss ? (
        <button
          type="button"
          onClick={onDismiss}
          className="absolute right-1 top-1 grid h-11 w-11 cursor-pointer place-items-center rounded-md text-mut hover:text-tx"
          aria-label="Fermer"
        >
          <Cross size={14} />
        </button>
      ) : null}
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3.5">
        <div className="min-w-0 flex-[1_1_200px] pr-8">
          <p className="font-display text-2xl uppercase leading-tight tracking-[1px]">{title}</p>
          <p className="mt-1 text-[15px] text-mut">
            {intro.subtitle ? `${intro.subtitle} ` : ""}
            <span className="whitespace-nowrap">Contre {intro.opponentName}.</span>
          </p>
          {hasElo ? (
            <p className="mt-2 font-mono text-[15px]">
              <span className={delta! >= 0 ? "text-ok" : "text-bad"}>
                {delta! > 0 ? "+" : delta! < 0 ? "−" : ""}
                {Math.abs(delta!)} Elo
              </span>
              <span className="text-dim"> · {intro.eloAfter} Elo</span>
            </p>
          ) : intro.isGuest ? (
            <p className="mt-2 text-sm text-dim">
              Mode invité : connectez-vous pour enregistrer vos parties et votre Elo.
            </p>
          ) : null}
        </div>
        {primaryAction || secondaryAction ? (
          <div className="flex flex-wrap gap-2.5">
            {primaryAction ? (
              <Button onClick={primaryAction.onClick}>{primaryAction.label}</Button>
            ) : null}
            {secondaryAction ? (
              <Button variant="secondary" onClick={secondaryAction.onClick}>
                {secondaryAction.label}
              </Button>
            ) : null}
          </div>
        ) : null}
      </div>
    </div>
  );
}
