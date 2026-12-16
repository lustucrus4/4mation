import type { SVGProps } from "react";

/**
 * Pictogrammes dessinés en SVG : leur rendu ne dépend ni de la police ni des émojis du
 * système. Tous sont décoratifs (aria-hidden) ; le texte voisin porte le sens.
 */
type IconProps = SVGProps<SVGSVGElement> & { size?: number };

function Svg({ size = 16, children, ...rest }: IconProps) {
  return (
    <svg
      viewBox="0 0 16 16"
      width={size}
      height={size}
      aria-hidden="true"
      focusable="false"
      className="inline-block shrink-0 align-[-0.125em]"
      {...rest}
    >
      {children}
    </svg>
  );
}

const stroke = {
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.6,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
};

export function ArrowRight(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M2.5 8h11M9 3.5 13.5 8 9 12.5" {...stroke} />
    </Svg>
  );
}

export function ArrowLeft(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M13.5 8h-11M7 3.5 2.5 8 7 12.5" {...stroke} />
    </Svg>
  );
}

export function Chevron(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M3 6l5 5 5-5" {...stroke} />
    </Svg>
  );
}

export function Check(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M3 8.5 6.5 12 13 4.5" {...stroke} strokeWidth={2} />
    </Svg>
  );
}

export function Cross(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M3.5 3.5l9 9M12.5 3.5l-9 9" {...stroke} strokeWidth={2} />
    </Svg>
  );
}

/** Étoile pleine : repère du meilleur coup. */
export function Star(props: IconProps) {
  return (
    <Svg {...props}>
      <path
        d="M8 1.3l2.05 4.2 4.6.65-3.35 3.25.8 4.6L8 11.85 3.9 14l.8-4.6L1.35 6.15l4.6-.65z"
        fill="currentColor"
      />
    </Svg>
  );
}

export function SkipStart(props: IconProps) {
  return (
    <Svg {...props}>
      <rect x="2" y="3" width="2" height="10" fill="currentColor" />
      <path d="M14 3v10L6 8z" fill="currentColor" />
    </Svg>
  );
}

export function StepBack(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M12 3v10L4 8z" fill="currentColor" />
    </Svg>
  );
}

export function StepForward(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M4 3v10l8-5z" fill="currentColor" />
    </Svg>
  );
}

export function SkipEnd(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M2 3v10l8-5z" fill="currentColor" />
      <rect x="12" y="3" width="2" height="10" fill="currentColor" />
    </Svg>
  );
}
