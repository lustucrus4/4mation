/**
 * Niveau « Adaptatif » : le site garde une estimation de votre Elo sur cet appareil et
 * demande au cerveau de jouer à cette force (identifiant brain_auto_<Elo>). Après chaque
 * partie contre lui, l'estimation monte si vous gagnez et descend si vous perdez : le bot
 * se règle vers environ une chance sur deux.
 */
export const ADAPTIVE_BOT_ID = "brain_auto";
const KEY = "4mation.adaptiveElo";
const DEFAULT = 1450;
const MIN = 1000;
const MAX = 2200;
const K = 60;

export function getAdaptiveElo(): number {
  const v = Number(localStorage.getItem(KEY));
  return Number.isFinite(v) && v >= MIN && v <= MAX ? Math.round(v) : DEFAULT;
}

export function hasAdaptiveElo(): boolean {
  return localStorage.getItem(KEY) !== null;
}

export function setAdaptiveElo(elo: number) {
  try {
    localStorage.setItem(KEY, String(Math.round(Math.min(MAX, Math.max(MIN, elo)))));
  } catch {
    /* ignore */
  }
}

/** score : 1 victoire, 0.5 nulle, 0 défaite (pour le joueur). Le bot jouait à l'Elo estimé. */
export function updateAdaptiveElo(score: number): number {
  const next = getAdaptiveElo() + K * (score - 0.5);
  setAdaptiveElo(next);
  return getAdaptiveElo();
}

export function apiBotId(selected: string): string {
  return selected === ADAPTIVE_BOT_ID ? `${ADAPTIVE_BOT_ID}_${getAdaptiveElo()}` : selected;
}
