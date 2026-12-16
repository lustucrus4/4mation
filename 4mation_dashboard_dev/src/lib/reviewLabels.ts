const LABELS: Record<string, string> = {
  best: "Meilleur coup",
  excellent: "Excellent",
  good: "Bon coup",
  inaccuracy: "Imprécision",
  mistake: "Erreur",
  blunder: "Gaffe",
  unknown: "Non analysé",
};

const COLORS: Record<string, string> = {
  best: "#5EE0A0",
  excellent: "#5EE0A0",
  good: "#B4AFE0",
  inaccuracy: "#FFC857",
  mistake: "#FF9F43",
  blunder: "#FF6B5E",
  unknown: "#8E88C8",
};

export function classificationLabel(c: string): string {
  return LABELS[c] ?? c;
}

export function classificationColor(c: string): string {
  return COLORS[c] ?? COLORS.unknown;
}

const PHASE_LABELS: Record<string, string> = {
  opening: "Ouverture",
  middlegame: "Milieu de partie",
  endgame: "Finale",
};

export function phaseLabel(p: string): string {
  return PHASE_LABELS[p] ?? p;
}

const NATURE_LABELS: Record<string, string> = {
  proven: "Prouvé",
  estimated: "Estimé",
  unknown: "Non analysé",
};

const NATURE_COLORS: Record<string, string> = {
  proven: "#5EE0A0",
  estimated: "#B4AFE0",
  unknown: "#8E88C8",
};

export function natureLabel(n: string): string {
  return NATURE_LABELS[n] ?? n;
}

export function natureColor(n: string): string {
  return NATURE_COLORS[n] ?? NATURE_COLORS.unknown;
}
