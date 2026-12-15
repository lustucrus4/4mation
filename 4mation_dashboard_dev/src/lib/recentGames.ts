/**
 * Dernières parties terminées sur cet appareil (contre l'IA ou dans l'entraîneur), gardées
 * dans le navigateur : elles servent aux puzzles « Mes erreurs », même sans compte.
 */
export interface RecentGame {
  id: string;
  history: { row: number; col: number }[];
  human_color: number;
  finished_at: string;
  label: string;
}

const KEY = "4mation.recentGames";
const MAX = 20;

export function loadRecentGames(): RecentGame[] {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(raw) ? (raw as RecentGame[]) : [];
  } catch {
    return [];
  }
}

export function rememberGame(
  history: { row: number; col: number }[],
  humanColor: number,
  label: string
) {
  if (history.length < 4) return;
  const moves = history.map((m) => ({ row: m.row, col: m.col }));
  const id = moves.map((m) => `${m.row}${m.col}`).join("");
  const games = loadRecentGames().filter((g) => g.id !== id);
  games.unshift({ id, history: moves, human_color: humanColor, finished_at: new Date().toISOString(), label });
  try {
    localStorage.setItem(KEY, JSON.stringify(games.slice(0, MAX)));
  } catch {
    /* stockage plein ou interdit : tant pis */
  }
}
