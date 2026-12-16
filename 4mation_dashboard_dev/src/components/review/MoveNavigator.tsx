import type { ReactNode } from "react";
import { SkipEnd, SkipStart, StepBack, StepForward } from "../ui/icons";

interface MoveNavigatorProps {
  moveIndex: number;
  maxMove: number;
  onChange: (index: number) => void;
  disabled?: boolean;
  /** Masque uniquement le retour au début de partie. */
  hideStart?: boolean;
}

function NavButton({
  label,
  disabled,
  onClick,
  children,
}: {
  label: string;
  disabled: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className="grid min-h-11 w-12 shrink-0 cursor-pointer place-items-center rounded-md border border-neut text-tx hover:border-mut hover:bg-hover disabled:cursor-not-allowed disabled:opacity-40"
    >
      {children}
    </button>
  );
}

/** Relecture : début, précédent, numéro du coup, suivant, fin. */
export default function MoveNavigator({
  moveIndex,
  maxMove,
  onChange,
  disabled = false,
  hideStart = false,
}: MoveNavigatorProps) {
  const atStart = disabled || moveIndex === 0;
  const atEnd = disabled || moveIndex >= maxMove;
  return (
    <div className="mt-3.5 flex items-center gap-2">
      {!hideStart && (
        <NavButton label="Début de la partie" disabled={atStart} onClick={() => onChange(0)}>
          <SkipStart />
        </NavButton>
      )}
      <NavButton label="Coup précédent" disabled={atStart} onClick={() => onChange(Math.max(0, moveIndex - 1))}>
        <StepBack />
      </NavButton>
      <span className="flex-1 text-center font-mono text-sm text-mut" aria-live="polite">
        coup {moveIndex} / {maxMove}
      </span>
      <NavButton label="Coup suivant" disabled={atEnd} onClick={() => onChange(Math.min(maxMove, moveIndex + 1))}>
        <StepForward />
      </NavButton>
      <NavButton label="Dernier coup" disabled={atEnd} onClick={() => onChange(maxMove)}>
        <SkipEnd />
      </NavButton>
    </div>
  );
}
